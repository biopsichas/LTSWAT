import os
import pandas as pd
from enum import  Enum
from typing import List
OutputFrequencies=Enum('OutputFrequencies','day mon yr aa')
OutputTypes=Enum('OutputTypes','ls_wb ls_ls ls_pw reservoir channel aquifer hru_wb hru_ls hru_pw ru')

lsu_wb_file='lsunit_wb_{}.txt'
lsu_ls_file='lsunit_ls_{}.txt'
lsu_pw_file='lsunit_pw_{}.txt'
reservoirfile='reservoir_{}.txt'
channelsdfile='channel_sd_{}.txt'
aquifer_file='aquifer_{}.txt'
hru_wb_file='hru_wb_{}.txt'
hru_ls_file='hru_ls_{}.txt'
hru_pw_file='hru_pw_{}.txt'
ru_file='ru_{}.txt'

out_file_templates={
    OutputTypes.ls_wb:{'file':lsu_wb_file},
    OutputTypes.ls_ls:{'file':lsu_ls_file},
    OutputTypes.ls_pw:{'file':lsu_pw_file},
    OutputTypes.reservoir:{'file':reservoirfile},
    OutputTypes.channel:{'file':channelsdfile},
    OutputTypes.aquifer:{'file':aquifer_file, 'filter':lambda x:x[~x['name'].str.contains('deep')]},
    OutputTypes.hru_wb: {'file': hru_wb_file},
    OutputTypes.hru_ls: {'file': hru_ls_file},
    OutputTypes.hru_pw: {'file': hru_pw_file},
    OutputTypes.ru:{'file': ru_file},
}


def readSwatPlusOutput(filename):
    df = pd.read_csv(filename, sep='\s+', header=0, skiprows=[0, 2])
    df.index = pd.to_datetime({'year': df['yr'], 'month': df['mon'], 'day': df['day']})
    df=df.set_index([df.index, df['unit']])
    return df
def read_multiple(casedirectory,
                  filetypes:List[OutputTypes],
                  frequency:OutputFrequencies=OutputFrequencies.day,
                  substance_pars=None, startdate=None, enddate=None, filter=None):
    filenames=[]
    dfl={}
    for ft in filetypes:
        if  ft in out_file_templates:
            t=out_file_templates[ft]
            fn = casedirectory + '\\' + t['file'].format(frequency.name)
            if os.path.exists(fn):
                filenames.append(fn)
                df = readSwatPlusOutput(fn)
                if 'filter' in t:
                    df=t['filter'](df)
                dfl[ft.name]=df
            else:
                print(f'Warning. File {fn} does not exist!')
    if len(dfl)>0:
        df=pd.concat(dfl, axis=1)
        if filter is not None:
            df = filter(df)
        if startdate is not None:
            df = df[df.index.get_level_values(0) >= startdate]
        if enddate is not None:
            df = df[df.index.get_level_values(0) < enddate]
        if substance_pars is None:
            return df
        else:
            return convert_output(df, substance_pars)
    return None




def read_output(filename, substance_pars=None, startdate=None, enddate=None, filter=None):
    """
    filename
    reads file *.txt of SWAT+  into pandas Dataframe
    substance_pars is list of tuples of length 2
    each tuples first item is substance name, second is lambda function working on a distionary/pandas row/pandas dataframe of values corresponding to one row of output.* file
    startdate, enddate -
    iprint = (1-daily, 2-yearly)

    """
    if os.path.exists(filename):
        df = readSwatPlusOutput(filename)
        if filter is not None:
            df = filter(df)
        if startdate is not None:
            df = df[df.index.get_level_values(0) >= startdate]
        if enddate is not None:
            df = df[df.index.get_level_values(0) < enddate]
        if substance_pars is None:
            return df
        else:
            return convert_output(df, substance_pars)
    else:
        print("WARNING: file ", filename, " does not exist!")

def convert_output(dfin, substance_pars):
    """
    substance_pars is list of tuples of length 2 or callable function that takes input dataframe and prepares output dataframe
    each tuples first item is substance name, second is lambda function working on a dictionary/pandas row/pandas dataframe of values corresponding to one row of output.* file
    """
    if callable(substance_pars):
        df_out = substance_pars(dfin)
    else:
        df_out = pd.DataFrame(index=dfin.index)
        for j in range(len(substance_pars)):
            if substance_pars[j][1] != None:
                df_out[substance_pars[j][0]] = substance_pars[j][1](dfin)
    return df_out.unstack().swaplevel(0, 1, axis=1).sort_index(axis=1)
