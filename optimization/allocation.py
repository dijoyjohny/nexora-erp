"""OR-Tools version of NEXORA milestone 1's protected-target stock policy.
Advisory single-SKU redistribution; no inventory writes or transport costs.
"""
from ortools.sat.python import cp_model

def plan_two_branches(a,b,target_a,target_b,cap):
    # All numbers are whole decision units: pieces or grams (0.001 kg).
    if any(not isinstance(v,int) or v<0 or v>10**9 for v in (a,b,target_a,target_b,cap)):
        raise ValueError('Planning inputs exceed the supported range.')
    m=cp_model.CpModel()
    ab=m.new_int_var(0,min(max(0,a-target_a),max(0,target_b-b),cap),'A_to_B')
    ba=m.new_int_var(0,min(max(0,b-target_b),max(0,target_a-a),cap),'B_to_A')
    m.add(ab+ba<=cap)
    # Minimize residual shortage; under these bounds each transferred unit reduces it by one.
    m.maximize(ab+ba)
    s=cp_model.CpSolver();s.parameters.max_time_in_seconds=5;s.parameters.num_search_workers=1
    status=s.solve(m)
    if status!=cp_model.OPTIMAL:raise ValueError('No proven optimal plan; try a smaller instance.')
    x,y=s.value(ab),s.value(ba)
    aa,bb=a-x+y,b+x-y
    return {'status':'OPTIMAL','a_to_b':x,'b_to_a':y,'after_a':aa,'after_b':bb,'shortage_before':max(0,target_a-a)+max(0,target_b-b),'shortage_after':max(0,target_a-aa)+max(0,target_b-bb)}
