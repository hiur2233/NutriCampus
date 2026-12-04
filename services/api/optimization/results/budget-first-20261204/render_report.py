"""Render exact recorded price comparisons; optional development matplotlib only."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
records=[json.loads(l) for l in (ROOT/'acceptance-reviewed/observations.jsonl').read_text().splitlines()]
audits=json.loads((ROOT/'acceptance-reviewed/price-audit.json').read_text())[:6]
fig,axes=plt.subplots(1,2,figsize=(10,4),sharey=True,layout='constrained')
table=[]
for ax,can,label in zip(axes,('家和堂','养贤府'),('Jiahetang','Yangxianfu')):
    subset=[a for a in audits if a['payload']['canteen']==can]
    budgets=[a['payload']['budget_fen']/100 for a in subset]
    old=[];near=[];economy=[]
    for a in subset:
        case=a['payload']
        before=next(r for r in records if r['phase']=='price_comparison' and r['repeat']==0 and r['variant']=='pr24' and r['payload']==case)
        after=next(r for r in records if r['phase']=='price_comparison' and r['repeat']==0 and r['variant']=='budget_cp_sat' and r['payload']==case)
        prices=[p['price_fen'] for p in after['plans']]
        old.append(before['plans'][0]['price_fen']/100);near.append(prices[0]/100);economy.append(prices[-1]/100)
        table.append({'canteen':can,'budget_fen':case['budget_fen'],'attainable_max_fen':a['maximum_fen'],
                      'pr24_first_fen':before['plans'][0]['price_fen'],'new_first_fen':prices[0],
                      'new_second_fen':prices[1],'economy_fen':prices[-1]})
    ax.plot(budgets,near,'o-',color='#1768ac',label='New first two / attainable max')
    ax.plot(budgets,old,'s--',color='#b14931',label='PR24 first plate')
    ax.plot(budgets,economy,'^:',color='#30834b',label='New economy plate')
    ax.set(title=label,xlabel='Budget (CNY)',xticks=[15,20,30],ylim=(0,32))
    ax.grid(alpha=.2)
axes[0].set_ylabel('Plate price (CNY)')
axes[1].legend(loc='upper left',fontsize=8)
fig.suptitle('1197-row campus reference: fixed canteen, no exclusions, unrestricted taste\nReference supply unknown; prices are not nutrition scores',fontsize=10)
for ext in ('png','svg','pdf'):fig.savefig(ROOT/f'budget-prices.{ext}',dpi=160)
p=ROOT/'budget-prices.svg';p.write_text('\n'.join(l.rstrip() for l in p.read_text().splitlines())+'\n')
with (ROOT/'price-comparison.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator='\n');writer.writeheader();writer.writerows(table)
print('Recorded comparison rendered to PNG/SVG/PDF and CSV.')
