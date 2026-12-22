"""Counterfactual checks with a shared deadline; no proof from timeout."""
from time import monotonic
from engine import solve, audit, InfeasibleError
from conflicts import diagnose

def verify(data, result, budget=60):
    audit(data,result)
    deadline=monotonic()+budget
    profile=result.get('profile','balanced')
    order={'balanced':[0,1,6,2,3,4,5],'fair':[0,4,1,6,2,3,5],'efficient':[3,6,2,0,1,4,5]}[profile]
    output=[]
    for issue in diagnose(data,result)['issues']:
        item=dict(issue,classification='ungeklaert')
        if issue['kind'] not in ('target_deviation','solo','mixed_building'):
            output.append(item); continue
        remaining=deadline-monotonic()
        if remaining>0:
            try:
                alt=solve(data,profile,time_limit=min(remaining,10),probe=issue)
                audit(data,alt)
                before=tuple(result['scores'][i] for i in order)
                after=tuple(alt['scores'][i] for i in order)
                item.update(alternative_scores=alt['scores'],alternative_status=alt['status'])
                if after<=before: item['classification']='vermeidbar'
                elif alt['status']=='optimal': item['classification']='zielkonflikt'
            except InfeasibleError: item['classification']='unvermeidbar'
            except RuntimeError as e: item['detail']=str(e)
        output.append(item)
    return output
