"""Budget-first product portfolio; frozen TASK-006 research policy stays separate.

Session history is explicit, bounded and caller-owned. Never keep global user
history, infer ingredient labels, or equate previous_ids with explicit locks.
"""
from collections import Counter, defaultdict
import itertools
import time

from .validation import conditions, validate_dishes, validate_plan
from . import solver

MAX_HISTORY = 20


def context(value, dishes):
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value)-{'recent_plan_ids', 'required_ids'}:
        raise ValueError('recommendation_context 只接受 recent_plan_ids、required_ids')

    def ids(value, sizes):
        if (not isinstance(value, list) or len(value) not in sizes
                or any(not isinstance(i, str) or not i.strip() or len(i) > 100 for i in value)
                or len(set(value)) != len(value)):
            raise ValueError('近期餐盘/明确保留菜品编号格式无效')
        return tuple(value)

    required = ids(value.get('required_ids', []), range(4))
    recent = value.get('recent_plan_ids', [])
    if not isinstance(recent, list) or len(recent) > MAX_HISTORY:
        raise ValueError('recent_plan_ids 最多20个餐盘')
    inventory = {d['id']: d for d in dishes}
    recent_keys = []
    for record in recent:
        record = ids(record, (1, 3))
        # A refreshed menu may remove an ID. Ignore that entire obsolete plate,
        # never reinterpret a partial plate as an exact recent recommendation.
        if all(i in inventory for i in record):
            old = [inventory[i] for i in record]
            categories = sorted(d['category'] for d in old)
            if (categories not in (['套餐'], sorted(solver.CATEGORIES))
                    or len({d['canteen'] for d in old}) != 1):
                raise ValueError('近期记录必须为同食堂完整餐盘')
            key = frozenset(solver._identity(inventory[i]) for i in record)
            if key not in recent_keys:
                recent_keys.append(key)
    return required, recent_keys


def _key(items):
    return frozenset(solver._identity(d) for d in items)


def _rank(items, c, recent, overlaps, role):
    price = sum(d['price_fen'] for d in items)
    old_keep, old_goal, _ = solver.objective(items, c)
    if role == 'maximum':
        return (-price,)
    if role == 'economy':
        return (price, old_goal, old_keep)
    return (int(_key(items) in recent), -price,
            sum(overlaps[solver._identity(d)] for d in items), old_goal, old_keep)


def solve_budget(payload, dishes, *, backend='cp_sat', time_limit_s=2.0, seed=0,
                 threads=1, prune=True, recommendation_context=None):
    """Two near-budget plates, then a reserved global economy plate.

    Near means within 10% (at least ¥1) of the proved attainable maximum,
    not necessarily of an unattainable user ceiling. Novelty precedes price
    only inside that band. The second price is capped at the first, preserving
    descending display even when avoiding history. If the band has no second
    distinct plate, widen it without relaxing any user hard constraint.
    """
    solver._options(time_limit_s, seed, threads)
    if backend not in ('cp_sat', 'enumeration'):
        raise ValueError('backend 应为 cp_sat 或 enumeration')
    started, start = time.perf_counter(), time.monotonic()
    c, dishes = conditions(payload), validate_dishes(dishes)
    required, recent = context(recommendation_context, dishes)
    timers = dict.fromkeys(('import','validation','filter','build','search','verification','total'), 0.0)
    timers['validation'] = (time.perf_counter()-started)*1000
    mark = time.perf_counter()
    cp = solver._cp_module() if backend == 'cp_sat' else None
    timers['import'] = (time.perf_counter()-mark)*1000 if cp else 0.0
    deadline = start + time_limit_s + timers['import']/1000
    mark = time.perf_counter()
    candidates, facts = solver._prepare(dishes, c, prune, required=required, history_count=len(recent))
    facts['pruning_policy'] = 'exact_price_history_adaptive' if prune else 'none'
    timers['filter'] = (time.perf_counter()-mark)*1000
    records, stage_log = [], []
    max_price, min_price, near_floor = None, None, None
    max_proven = min_proven = False
    termination = 'optimal'
    overlaps = Counter(identity for plate in recent for identity in plate)
    pools = defaultdict(lambda: defaultdict(list))
    for d in candidates:
        pools[d['canteen']][d['category']].append(d)
    if cp:
        mark = time.perf_counter()
        base, x, price, keep, preference = solver._build_model(cp, candidates, c)
        inventory = {d['id']: i for i,d in enumerate(candidates)}
        for identifier in required:
            base.add(x[inventory[identifier]] == 1) if identifier in inventory else base.add(False)
        timers['build'] += (time.perf_counter()-mark)*1000

    def search(role, banned=(), floor=0, ceiling=None):
        nonlocal termination
        ceiling = c['budget'] if ceiling is None else ceiling
        mark = time.perf_counter()
        if time.monotonic() >= deadline:
            termination = 'feasible_timeout' if records else 'timeout'
            return None, False, 'timeout'
        if cp:
            stage = base.clone()
            stage.add(price >= floor)
            stage.add(price <= ceiling)
            for plate in banned:
                stage.add(sum(v for v,d in zip(x,candidates) if solver._identity(d) not in plate) >= 1)
            if role == 'maximum':
                expression = -price
            elif role == 'economy':
                expression = (price*3+(2-preference))*4+(3-keep)
            else:
                seen = []
                for i, plate in enumerate(recent):
                    b = stage.new_bool_var(f'recent_{i}')
                    outside = sum(v for v,d in zip(x,candidates) if solver._identity(d) not in plate)
                    stage.add(outside == 0).only_enforce_if(b)
                    stage.add(outside >= 1).only_enforce_if(b.Not())
                    seen.append(b)
                # Distinct recent semantic plates are mutually exclusive, so
                # seen<=1. Each item contributes at most len(recent)+2 overlaps.
                overlap = sum(v*overlaps[solver._identity(d)] for v,d in zip(x,candidates))
                bound = 3*(len(recent)+2)
                expression = (((sum(seen)*(c['budget']+1)-price)*(bound+1)+overlap)*3+(2-preference))*4+(3-keep)
            stage.minimize(expression)
            timers['build'] += (time.perf_counter()-mark)*1000
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                termination = 'feasible_timeout' if records else 'timeout'
                return None, False, 'timeout'
            engine = cp.CpSolver()
            engine.parameters.max_time_in_seconds = remaining
            engine.parameters.num_search_workers = threads
            engine.parameters.random_seed = seed
            engine.parameters.cp_model_presolve = False
            engine.parameters.cp_model_probing_level = 0
            engine.parameters.linearization_level = 2
            mark = time.perf_counter()
            status = engine.solve(stage)
            timers['search'] += (time.perf_counter()-mark)*1000
            stage_log.append({'role':role, 'status':engine.status_name(status), 'floor_fen':floor, 'ceiling_fen':ceiling})
            if status == cp.MODEL_INVALID:
                raise RuntimeError('预算排序模型无效: '+stage.validate())
            if status == cp.INFEASIBLE:
                return None, True, 'infeasible'
            if status not in (cp.OPTIMAL,cp.FEASIBLE):
                termination = 'feasible_timeout' if records else 'timeout'
                return None, False, 'timeout'
            items = [d for v,d in zip(x,candidates) if engine.value(v)]
            proven = status == cp.OPTIMAL
        else:
            items, best = None, None
            proven = True
            for pool in pools.values():
                plates = itertools.chain(((d,) for d in pool['套餐']),
                    itertools.product(*(pool[k] for k in solver.CATEGORIES)))
                for plate in plates:
                    if time.monotonic() >= deadline:
                        proven = False
                        break
                    total = sum(d['price_fen'] for d in plate)
                    ids = {d['id'] for d in plate}
                    if (not floor <= total <= ceiling or not set(required).issubset(ids)
                            or _key(plate) in banned
                            or c['taste'] == 'spicy' and not any(d['spicy'] is True for d in plate)):
                        continue
                    rank = (*_rank(plate,c,recent,overlaps,role),tuple(sorted(ids)))
                    if best is None or rank < best:
                        items, best = plate, rank
                if not proven:
                    break
            timers['search'] += (time.perf_counter()-mark)*1000
            stage_log.append({'role':role,'status':'OPTIMAL' if proven else 'TIMEOUT','floor_fen':floor,'ceiling_fen':ceiling})
        if not proven:
            termination = 'feasible_timeout' if items or records else 'timeout'
        return items, proven, 'ok' if items else 'infeasible' if proven else 'timeout'

    maximum, max_proven, state = search('maximum')
    if maximum:
        max_price = sum(d['price_fen'] for d in maximum)
        # Keep a safe incumbent even if later stages exhaust the shared budget.
        records = [(maximum,False,'near_budget')]
    if maximum and max_proven:
        economy, min_proven, state = search('economy')
        if economy:
            min_price = sum(d['price_fen'] for d in economy)
            records = [(maximum,False,'near_budget')]
            if _key(economy) != _key(maximum):
                records.append((economy,min_proven,'economy' if min_proven else 'economy_candidate'))
        if economy and min_proven:
            reserved = _key(economy)
            near_floor = max(0,max_price-max(100,(max_price+9)//10))
            # Do not let reserving a cheap same-name offering suppress the
            # attainable maximum of that very dish at another fixed price.
            collision = _key(maximum) == reserved and max_price > min_price
            near, banned = [], [] if collision else [reserved]
            ceiling = c['budget']
            for index in range(2):
                item, proof, state = search('near_budget',banned,near_floor,ceiling)
                if item is None and state == 'infeasible':
                    item, proof, state = search('near_budget',banned,0,ceiling)
                if item is None:
                    break
                near.append((item,proof,'near_budget'))
                banned.append(_key(item))
                if not index and reserved != _key(item) and reserved not in banned:
                    banned.append(reserved)
                overlaps.update(solver._identity(d) for d in item)
                ceiling = sum(d['price_fen'] for d in item)
                if not proof:
                    break
            if any(_key(item) == reserved for item,_,_ in near):
                replacement, proof, state = search('economy', [_key(item) for item,_,_ in near], ceiling=ceiling)
                records = near + ([(replacement,proof,'economy' if proof else 'economy_candidate')] if replacement else [])
            else:
                records = near + [(economy,True,'economy')]
            # If selection timed out before finding a near plate, retain the
            # envelope incumbent too (except an identical reserved economy).
            if not near and termination != 'optimal':
                if _key(maximum) != reserved:
                    records.insert(0,(maximum,False,'near_budget'))
                elif max_price > min_price:
                    records = [(maximum,False,'near_budget')]
    # Match proofs and roles to the actual descending presentation.
    records.sort(key=lambda r: -sum(d['price_fen'] for d in r[0]))
    for items,_,_ in records:
        if not validate_plan([d['id'] for d in items],payload,dishes,required_ids=required)['pass']:
            raise RuntimeError('预算/会话结果与独立硬约束校验不一致')
    result = solver._result([r[0] for r in records],payload,dishes,c,backend,termination,
        proven=[r[1] for r in records],timers=timers,started=started,**facts)
    diag = result['diagnostics']
    diag['legacy_objectives'] = diag.pop('objectives')
    diag['objective_definition'] = 'required IDs hard; near-band unseen, descending price, dish diversity; reserved minimum-price plate'
    diag.update(policy='budget_first_v2',max_feasible_price_fen=max_price if max_proven else None,
        max_price_proven=bool(maximum) and max_proven,min_feasible_price_fen=min_price if min_proven else None,
        near_floor_fen=near_floor,display_roles=[r[2] for r in records],
        recent_history_received=recommendation_context is not None,recent_plate_count=len(recent),
        required_ids=list(required),stages=stage_log,time_limit_s=time_limit_s,seed=seed,threads=threads)
    for plan,(_,_,role) in zip(result['plans'],records):
        plan['reason'] = ('当前硬约束与不同菜名搭配要求下的省钱方案。' if role == 'economy' else
            '已找到的省钱候选，尚未完成最优性证明。' if role == 'economy_candidate' else
            '预算内接近可行价格上限的搭配；同一近预算范围内优先避开近期餐盘，再减少重复配菜。')
        plan['reason'] += '价格不代表营养优劣。'
    if max_proven and max_price is not None and max_price < c['budget']:
        result['warnings'].append(f"当前条件下最高可行总价为 ¥{max_price/100:.2f}（预算 ¥{c['budget']/100:.2f}），可选搭配有限。")
    if required and not result['plans'] and result['status'] == 'infeasible':
        result['warnings'].append('无法同时保留指定菜品并满足当前硬约束，请确认保留菜品及冲突条件。')
    if result['plans'] and recent and _key(records[0][0]) in recent:
        result['warnings'].append('近预算范围内可选新搭配不足，首推允许重复近期餐盘；保留原忌口与预算条件。')
    if termination == 'optimal' and 0 < len(records) < 3:
        result['warnings'].append('在当前近预算轮换及不同菜名的展示条件下，可选方案不足三套。')
    return result
