"""Grounded, deterministic first step toward the NEXORA agent. No LLM yet.
All messages derive from authorized state; never invent causes or auto-act.
"""
def brief(state):
    low=[p for p in state['products'] if p['active'] and p['qty']<5000]
    return {'mode':'rules','day':state['day'],'branch':state['branch'],'posted_receipts_today':sum(x['receipts'] for x in state['stats']),'posted_sales_today':sum(x['sales'] for x in state['stats']),'low_stock':[{'sku':p['sku'],'name':p['name'],'qty':p['qty'],'uom':p['uom']} for p in low], 'next_step':'Review each low-stock item against verified demand, then use the advisory allocation planner. Low stock here means less than 5 PCS or KG; this is a practice threshold, not a forecast.'}
