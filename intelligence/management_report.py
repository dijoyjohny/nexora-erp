"""Deterministic, evidence-bound management report writer. No external AI service."""
def inr(paise):
    return f'₹{paise/100:,.2f}'
def generate(report):
    t=report['totals'];branches=report['branches'];products=report['products']
    if not t['receipts']:
        return [{'heading':'No posted practice sales','text':'No currently non-reversed receipts are recorded for the selected dates and authorized scope. Post a practice bill or change the date range.'}]
    out=[{'heading':'Sales overview','text':f"{t['receipts']} posted practice receipts recorded {inr(t['sales'])} of sales. Average receipt value is {inr(t['sales']//t['receipts'])} (rounded down to paise)."}]
    if len(branches)>1:
        leader=max(b['sales'] for b in branches)
        names=', '.join(b['name'] for b in branches if b['sales']==leader)
        share=leader/t['sales']*100 if t['sales'] else 0
        out.append({'heading':'Branch contribution','text':f'{names} leads or ties for the highest recorded sales, {inr(leader)} per leading branch ({share:.1f}% of the selected sales per leading branch). This comparison does not establish the causes of performance differences.'})
    if products:
        top=products[0];out.append({'heading':'Product contribution','text':f"{top['name']} ({top['sku']}) ranks first by recorded sales value: {inr(top['sales'])}. Quantity is {top['qty']/1000:g} {top['uom']}; quantities in unlike units are not added together."})
    if t['reversed']:
        out.append({'heading':'Reversals require review','text':f"{t['reversed']} selected-date receipts are currently reversed, with original value {inr(t['reversed_value'])}. This is not a record of money refunded."})
    low=[r for r in report['inventory'] if r['active'] and r['closing']<5000 and r['closing']>=0]
    if low:out.append({'heading':'Stock to review','text':f'{len(low)} branch–SKU balances are below the practice threshold of 5 units/kg at the range end. Verify demand, replenishment and stock counts before acting.'})
    return out
