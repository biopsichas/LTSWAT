import pandas as pd
import os
import settings
import numpy as np
def SaturationPressure(T):   #IN DEGc OUT:mbar
  return 10 ** ((0.7859+0.03477*T)/(1+0.00412*T))
def DewPoint(esat):
 l=np.log10(esat);
 return (l-0.7859)/(0.03477-0.00412*l)

def ReadWgnStations(filename):
    fn=os.path.splitext(filename)[0] + '.sta'
    df=pd.read_csv(fn, sep='\t')
    #df=df.set_index('id')
    xx,yy = settings.CoordSyst().WGS_to_LKS(df['lon'],df['lat'])
    df['x'] = xx
    df['y'] = yy
    return df
def ReadWgnData(filename):
    fn = os.path.splitext(filename)[0] + '.txt'
    df = pd.read_csv(fn, sep='\t')
    if all((df['dew_ave']>=0.0) & (df['dew_ave']<=1.0)):
        # convert relative humidit fraction to dewpoint - SWAT+ removed possibility to entry relative humidity fractions in wgn files
        tave=0.5*(df['tmp_max_ave']+df['tmp_min_ave'])
        df['dew_ave']=DewPoint(SaturationPressure(tave)*df['dew_ave'])
    return df
def Read(filename):
    return {'stations':ReadWgnStations(filename),'data':ReadWgnData(filename)}
