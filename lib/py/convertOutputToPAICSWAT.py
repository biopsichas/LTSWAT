import os
import pandas as pd
import numpy as np
import read_output
from read_output import OutputTypes, OutputFrequencies

outrch_shortname=[
   'AREA','FLOW_IN','FLOW_OUT','EVAP','TLOSS','SED_IN','SED_OUT','SEDCONC','ORGN_IN','ORGN_OUT','ORGP_IN',
   'ORGP_OUT','NO3_IN','NO3_OUT','NH4_IN','NH4_OUT','NO2_IN','NO2_OUT','MINP_IN','MINP_OUT','CHLA_IN',
   'CHLA_OUT','CBOD_IN','CBOD_OUT','DISOX_IN','DISOX_OUT'
   ,'SOLPST_IN','SOLPST_OUT','SORPST_IN','SORPST_OUT','REACTPST','VOLPST','SETTLPST','RESUSP_PST','DIFFUSEPST','REACBEDPST',
   'BURYPST','BED_PST','BACTP_OUT','BACTLP_OUT','CMETAL#1','CMETAL#2','CMETAL#3','TOTN','TOTP','NO3CONC'
]
outputRCHFile='output.rch'
channelsdfile='channel_sd_day.txt'
outrch_map={
    'AREA':(channelsdfile,'area'),
    'FLOW_IN':(channelsdfile,'flo_in'),
    'FLOW_OUT':(channelsdfile,'flo_out'),
    'EVAP':(channelsdfile,'evap'),
    'TLOSS':(channelsdfile,'seep'),
    'SED_IN':(channelsdfile,'sed_in'),
    'SED_OUT':(channelsdfile,'sed_out'),
    'ORGN_IN': (channelsdfile, 'orgn_in'),
    'ORGN_OUT': (channelsdfile, 'orgn_out'),
    'ORGP_IN': (channelsdfile,'sedp_in'),
    'ORGP_OUT': (channelsdfile,'sedp_out'),
    'NO3_IN': (channelsdfile, 'no3_in'),
    'NO3_OUT': (channelsdfile, 'no3_out'),
    'NH4_IN': (channelsdfile, 'nh3_in'),
    'NH4_OUT': (channelsdfile, 'nh3_out'),
    'NO2_IN': (channelsdfile, 'no2_in'),
    'NO2_OUT': (channelsdfile, 'no2_out'),
    'MINP_IN': (channelsdfile, 'solp_in'),
    'MINP_OUT': (channelsdfile, 'solp_out'),
    'CHLA_IN': (channelsdfile, 'chla_in'),
    'CHLA_OUT': (channelsdfile, 'chla_out'),
    'CBOD_IN': (channelsdfile, 'cbod_in'),
    'CBOD_OUT': (channelsdfile, 'cbod_out'),
    'DISOX_IN': (channelsdfile, 'dox_in'),
    'DISOX_OUT': (channelsdfile, 'dox_out'),
}
rch_setings={
    'fields':outrch_shortname,
    'map': outrch_map,
    'outfile':outputRCHFile,
    'indexfields':[('RCH','unit','%11d',11),('GIS','gis_id','%8d',8),('MON','jday','%6d',6)],
    'dataformat':('%12.4e',12)
}



outres_shortname=['VOLUME', 'FLOW_IN', 'FLOW_OUT', 'PRECIP', 'EVAP', 'SEEPAGE', 'SED_IN', 'SED_OUT', 'SED_CONC', 'ORGN_IN',
'ORGN_OUT', 'RES_ORGN', 'ORGP_IN', 'ORGP_OUT', 'RES_ORGP', 'NO3_IN', 'NO3_OUT', 'RES_NO3', 'NO2_IN', 'NO2_OUT',
'RES_NO2', 'NH3_IN', 'NH3_OUT', 'RES_NH3', 'MINP_IN', 'MINP_OUT', 'RES_MINP', 'CHLA_IN', 'CHLA_OUT', 'SECCHIDEPTH']
outputRESFile='output.rsv';
reservoirfile='reservoir_day.txt'
outres_map={
    'VOLUME':(None,None),
    'FLOW_IN': (reservoirfile, 'flo_in',1/86400.0),
    'FLOW_OUT': (reservoirfile, 'flo_out',1/86400.0),
    'PRECIP': (reservoirfile, 'precip'),
    'EVAP': (reservoirfile, 'evap'),
    'SEEPAGE': (reservoirfile, 'seep'),
    'SED_IN': (reservoirfile, 'sed_in'),
    'SED_OUT': (reservoirfile, 'sed_out'),
    'ORGN_IN': (reservoirfile, 'orgn_in'),
    'ORGN_OUT': (reservoirfile, 'orgn_out'),
    'ORGP_IN': (reservoirfile, 'sedp_in'),
    'ORGP_OUT': (reservoirfile, 'sedp_out'),
    'NO3_IN': (reservoirfile, 'no3_in'),
    'NO3_OUT': (reservoirfile, 'no3_out'),
    'NH4_IN': (reservoirfile, 'nh3_in'),
    'NH4_OUT': (reservoirfile, 'nh3_out'),
    'NO2_IN': (reservoirfile, 'no2_in'),
    'NO2_OUT': (reservoirfile, 'no2_out'),
    'MINP_IN': (reservoirfile, 'solp_in'),
    'MINP_OUT': (reservoirfile, 'solp_out'),
    'CHLA_IN': (reservoirfile, 'chla_in'),
    'CHLA_OUT': (reservoirfile, 'chla_out'),
    'CBOD_IN': (reservoirfile, 'cbod_in'),
    'CBOD_OUT': (reservoirfile, 'cbod_out'),
    'DISOX_IN': (reservoirfile, 'dox_in'),
    'DISOX_OUT': (reservoirfile, 'dox_out'),
}
res_setings={
    'fields':outres_shortname,
    'map': outres_map,
    'outfile':outputRESFile,
    'indexfields':[('RCH','unit','%14d',14),('MON','jday','%5d',5)],
    'dataformat':('%12.4e',12)
}
outsub_shortname=[
    'AREA',
   'PRECIP','SNOMELT','PET','ET','SW','PERC','SURQ','GW_Q','WYLD','SYLD',
   'ORGN','ORGP','NSURQ','SOLP','SEDP'
# VERSION 2012  has 1 additional space between GWNO3 and CHOLA
    ,'LATQ','LATNO3','GWNO3','CHOLA','CBODU','DOXQ','TNO3']
outputSUBFile='output.sub'
lsu_wb_file='lsunit_wb_day.txt'
lsu_ls_file='lsunit_ls_day.txt'
aquifer_file='aquifer_day.txt' #('aquifer_day.txt', lambda x:x[~x['name'].str.contains('deep')])
outsub_map={
    'PRECIP':(lsu_wb_file,'precip'),
    'SNOMELT': (lsu_wb_file, 'snomlt'),
    'PET': (lsu_wb_file, 'pet'),
    'ET': (lsu_wb_file, 'et'),
    'SW': (lsu_wb_file, 'sw_final'),
    'PERC': (lsu_wb_file, 'perc'),
    'SURQ': (lsu_wb_file, 'surq_gen'),
    'WYLD': ([OutputTypes.ls_wb, OutputTypes.aquifer], lambda a:a[('ls_wb','wateryld')]+a[('aquifer','flo')]),
    'LATQ': (lsu_wb_file, 'latq'),
    'SYLD':(lsu_ls_file,'sedyld'),
    'ORGN': (lsu_ls_file, 'sedorgn'),
    'ORGP': (lsu_ls_file, 'sedorgp'),
    'NSURQ': (lsu_ls_file, 'surqno3'),
    'SOLP': (lsu_ls_file, 'surqsolp'),
    'LATNO3': (lsu_ls_file, 'lat3no3'),
    'TNO3': (lsu_ls_file, 'tileno3'),
    'GWNO3':(aquifer_file,'no3gw'),
    'GW_Q':(aquifer_file,'flo'),
}

sub_setings={
    'fields':outsub_shortname,
    'map': outsub_map,
    'outfile':outputSUBFile,
    'indexfields':[('SUB','unit','%11d',11),('GIS','gis_id','%8d',8),('MON','jday','%5d',5)],
    'dataformat':('%10.3e',10,{'CHOLA':('%11.4e',11)})
}
missing_value=0.0
def get_output_type(filename):
    t=None
    if filename == lsu_ls_file:
        t=OutputTypes.ls_ls
    elif filename == lsu_wb_file:
        t=OutputTypes.ls_wb
    elif filename == aquifer_file:
        t=OutputTypes.aquifer
    elif filename == channelsdfile:
        t=OutputTypes.channel
    elif filename == reservoirfile:
        t=OutputTypes.reservoir
    return t

def convert(casedirectory, settings, missing_value=missing_value, startdate=None, enddate=None):
    dfout=None
    outputtypes=set()
    for v in settings['map'].values():
        if v[0] is not None:
            if isinstance(v[0], str):
                outputtypes.add(get_output_type(v[0]))
            else:
                for t in v[0]:
                    outputtypes.add(t)


    #infiles = set([v[0] for v in settings['map'].values() if v[0] is not None])
    dfin = read_output.read_multiple(casedirectory, filetypes=outputtypes, frequency=OutputFrequencies.day,
                                                  startdate=startdate, enddate=enddate)
    if dfin is not None:
        if dfout is None:
            indx = {}
            tname=next(iter(outputtypes)).name
            for f1, f2, _, _ in settings['indexfields']:
                indx[f1] = dfin[(tname, f2)]
            dfout = pd.DataFrame(data=indx)
        for sn, v in settings['map'].items():
            if v[0] is not None:
                if isinstance(v[0], str):
                    t=get_output_type(v[0])
                    fn = (t.name, v[1])
                    value = dfin[fn]
                else:
                    if type(v[1])==tuple:
                        fn = v[1]
                        value = dfin[fn]
                    else:
                        func = v[1]
                        value = func(dfin)
                # print(f'Convert {sn} from  {fn}->{v[1]}')
                if len(v) > 2:
                    # coeff
                    dfout[sn] = value * v[2]
                else:
                    dfout[sn] = value

    # for vif in infiles:
    #     if type(vif)==tuple:
    #         fn=vif[0]
    #     else:
    #         fn=vif
    #     if os.path.exists(casedirectory+'\\'+fn):
    #         print('Reading file:',casedirectory+'\\'+fn)
    #         dfin = read_output.read_output( casedirectory+'\\'+fn,
    #                                         filter=vif[1] if type(vif)==tuple else None)
    #         if dfout is None:
    #             indx={}
    #             for f1, f2, _, _ in settings['indexfields']:
    #                 indx[f1]=dfin[f2]
    #             dfout = pd.DataFrame(data=indx)
    #         for sn, v in settings['map'].items():
    #             if v[0]==vif:
    #                 #print(f'Convert {sn} from  {fn}->{v[1]}')
    #                 if len(v)>2:
    #                     # coeff
    #                     dfout[sn] = dfin[v[1]]*v[2]
    #                 else:
    #                     dfout[sn]=dfin[v[1]]
    #     else:
    #         print(f"Warning, result file {casedirectory}\\{fn} does not exist")
    if dfout is not None:
        if startdate is not None:
            dfout=dfout[dfout.index.get_level_values(0)>=startdate]
        if enddate is not None:
            dfout=dfout[dfout.index.get_level_values(0)<enddate]
        # not assigned fields
        for sn in settings['fields']:
            if sn not in dfout.columns:
                dfout[sn]=missing_value
        # order of columns
        dfout=dfout[[v[0] for v in settings['indexfields']]+settings['fields']]

        fmt=[v[2] for v in settings['indexfields']]
        for f in settings['fields']:
            if len(settings['dataformat'])>2 and f in settings['dataformat'][2]:
                fmt.append(settings['dataformat'][2][f][0])
            else:
                fmt.append(settings['dataformat'][0])



        fout = casedirectory+'\\'+settings['outfile']

        with open(fout, 'w') as f:
            for i in range(8):
                f.write('\n')
            s=''
            idx = {v[0]: v[3] for v in settings['indexfields']}
            for c in dfout.columns:
                if c in idx:
                    n=idx[c]
                else:
                    if len(settings['dataformat']) > 2 and c in settings['dataformat'][2]:
                        n=settings['dataformat'][2][c][1]
                    else:
                        n=settings['dataformat'][1]
                s=s+f"{c:>{n}}"

            f.write(s+'\n')
            np.savetxt(f, dfout, fmt=fmt, delimiter='')
        return dfout
def convertAll(casedirectory, startdate=None, enddate=None):
    convert(casedirectory,rch_setings, startdate=startdate, enddate=enddate)
    convert(casedirectory,res_setings, startdate=startdate, enddate=enddate)
    convert(casedirectory,sub_setings, startdate=startdate, enddate=enddate)


