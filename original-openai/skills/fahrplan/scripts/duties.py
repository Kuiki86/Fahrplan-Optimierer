"""Confirmed boundary duties; no inference from unreviewed PDF labels."""
def duty(row,direction):
    key='early_duty' if direction=='hin' else 'bus_duty'
    value=row.get(key,False)
    if type(value) is not bool: raise ValueError('Aufsichtsmarker muss bool sein')
    return value
