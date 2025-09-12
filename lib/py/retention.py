# -*- coding: utf-8 -*-
#__author__ = 'Juris'
import os, datetime, copy
import pandas as pd
import settings
import result_processing
import read_output
from read_output import OutputTypes, OutputFrequencies

import numpy

substances = ["NO3", "NTOTAL", "PO4", "PTOTAL"]


def hru_filter(dfin, unit='hru'):
	dfout = pd.DataFrame(index=dfin.index)
	for col in [(f'{unit}_ls', 'surqno3'), (f'{unit}_ls', 'lat3no3'),
				(f'{unit}_ls', 'tileno3'), (f'{unit}_pw', 'percn'), (f'{unit}_ls', "sedorgn"),
				(f'{unit}_ls', 'surqsolp'), (f'{unit}_ls', "sedorgp")]:
		dfout[col[1]] = dfin[col]
	return dfout


def ru_filter(dfin):
	dfout = pd.DataFrame(index=dfin.index)
	dfout['NO3'] = dfin[('ru', 'no3')]
	dfout['NTOTAL'] = dfout["NO3"] + dfin[('ru', 'orgn')]
	dfout["PO4"] = dfin[('ru', 'solp')]
	dfout["PTOTAL"] = dfout["PO4"] + dfin[('ru', 'sedp')]
	return dfout


def ch_out_filter(dfin):
	dfout = pd.DataFrame(index=dfin.index)
	if 'channel' in dfin:
		dfout['NO3'] = dfin[('channel', 'no3_out')]
		dfout['NTOTAL'] = dfout["NO3"] + dfin[('channel', 'nh3_out')] + dfin[('channel', 'no2_out')] + dfin[
			('channel', 'orgn_out')]
		dfout["PO4"] = dfin[('channel', 'solp_out')]
		dfout["PTOTAL"] = dfout["PO4"] + dfin[('channel', 'sedp_out')]
	return dfout


def reservoir_out_filter(dfin):
	dfout = pd.DataFrame(index=dfin.index)
	if 'reservoir' in dfin:
		dfout['NO3'] = dfin[('reservoir', 'no3_out')]
		dfout['NTOTAL'] = dfout["NO3"] + dfin[('reservoir', 'nh3_out')] + dfin[('reservoir', 'no2_out')] + dfin[
			('reservoir', 'orgn_out')]
		dfout["PO4"] = dfin[('reservoir', 'solp_out')]
		dfout["PTOTAL"] = dfout["PO4"] + dfin[('reservoir', 'sedp_out')]
	return dfout

def get_hru_data_for_retention(wshed, startdate=None, enddate=None):
    def hru_for_apportionment(dfin):
        dfout = pd.DataFrame(index=dfin.index)
        dfout["NO3"]=dfin['surqno3']+dfin['no3gw']+dfin['lat3no3']+dfin['tileno3']
        dfout["NTOTAL"]=dfout["NO3"]+dfin["sedorgn"]
        dfout["PO4"] =dfin['surqsolp']+dfin['po4gw']
        dfout["PTOTAL"]=dfout["PO4"]+dfin["sedorgp"]
        return dfout
    def percn_grouper(x):
        psum = (x['percn']*x['area']).sum()    
        if psum>0.0:
            return x['percn']*x['area']/psum
        else:
            return 0.0    
    from read_output import OutputTypes,OutputFrequencies
    hrudata = read_output.read_multiple(settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir,
                                        [OutputTypes.hru_ls, OutputTypes.hru_pw],
                                        frequency=OutputFrequencies.yr,
                                        substance_pars=hru_filter,
                                        startdate=startdate,enddate=enddate
                                        )
    if hrudata is not None:
        hrudata=hrudata.stack(level=0)
        aquiferdata = read_output.read_multiple(settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir,
                                            [OutputTypes.aquifer],
                                            frequency=OutputFrequencies.yr,
                                            substance_pars=[('NO3GW',lambda x:x[('aquifer','no3gw')]),
                                                            ('PO4GW',lambda x:x[('aquifer','minp')])
                                                           ],
                                            startdate=startdate,enddate=enddate
                                            )
        import numpy as np
        hrudata['cmentnum']=0
        ind = np.array(hrudata.index.get_level_values(1))
        hrugwdata = {}

        for cment in wshed.catchments:
            aquiferno3=aquiferdata[cment.localsubbasinnr]['NO3GW']        
            aquiferpo4=aquiferdata[cment.localsubbasinnr]['PO4GW']        
            extmult = 	cment.externalarea  / (cment.externalarea +cment.area)
            cmentarea = (cment.area + cment.externalarea ) /1e4
            for hru in cment.HRUs:
                hrunum = hru.HRUnumWatershed
                hdh = ind == hrunum
                area = hru.area / cment.totHRUArea * cmentarea
                hrugwdata[hrunum] = (cment.localsubbasinnr, area)
                
                #hrudata.loc[hdh,'cmentnum']=cment.localsubbasinnr
                hrudata.loc[hdh,'no3gw']=np.array(aquiferno3)
                hrudata.loc[hdh,'po4gw']=np.array(aquiferpo4)
                #hrudata.loc[hdh,'area'] = area

        xx=np.array([hrugwdata[i] for i in ind]).T
        hrudata['cmentnum']=(xx[0]).astype('int')
        hrudata['area']=xx[1] 
        hru_no3gw=hrudata.groupby([hrudata.index.get_level_values(0),'cmentnum'], group_keys=False).apply( 
            lambda x:percn_grouper(x)*x['no3gw']*cmentarea/x['area'])
        if hru_no3gw.index.nlevels>2: hru_no3gw=hru_no3gw.droplevel([0,1], axis=0)
        hru_po4gw=hrudata.groupby([hrudata.index.get_level_values(0),'cmentnum'], group_keys=False).apply( 
            lambda x:percn_grouper(x)*x['po4gw']*cmentarea/x['area'])
        if hru_po4gw.index.nlevels>2: hru_po4gw=hru_po4gw.droplevel([0,1], axis=0)
        hrudata.loc[:,'no3gw'] = hru_no3gw if hru_no3gw.shape[0]==hrudata.shape[0] else np.array(hru_no3gw).flatten()
        hrudata.loc[:,'po4gw'] = hru_po4gw if hru_po4gw.shape[0]==hrudata.shape[0] else np.array(hru_po4gw).flatten()
        hrudata=hru_for_apportionment(hrudata) 
    return hrudata

def read_recall_con(filename):
    df=pd.read_csv(filename, sep='\t', header=0, skiprows=[0])
    df=df.iloc[:,0].str.split()
    columns=df.name.split()
    df=pd.DataFrame(df.to_list())
    df.columns = columns+['' for i in range(len(df.columns)-len(columns))]
    df['id']=df['id'].astype('int64')
    df['obj_id']=df['obj_id'].astype('int64')
    return df
def read_recall_rec(wshed):
    filename = settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir  + '/recall.rec'
    filename2 = settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir  + '/recall.con'
    df = None
    import os
    if os.path.exists(filename) and os.path.exists(filename2):
        df = pd.read_csv(filename, sep='\s+', header=0, skiprows=[0])
        df2 = read_recall_con(filename2)
        df = df2.merge(df[['id','file','rec_typ']], left_on='id', right_on='id')
    return df
def read_pointsource_file(wshed, psfilename, startdate=None, enddate=None):
    filename = settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir  + '/' + psfilename
    df = None
    import os
    if os.path.exists(filename):
        df = pd.read_csv(filename, sep='\s+', header=0, skiprows=[0, 1])
        df.index = pd.to_datetime({'year': df['yr'], 'month': df['mo'], 'day': df['day_mo']})
        if startdate is not None:
            df = df[df.index.get_level_values(0) >= startdate]
        if enddate is not None:
            df = df[df.index.get_level_values(0) < enddate]
    return df
def ps_filter(dfin):
    dfout = pd.DataFrame(index=dfin.index)
    dfout["NO3"]=dfin['no3']
    dfout["NTOTAL"]=dfout["NO3"]+dfin['nh3']+dfin['no2']+dfin['orgn']
    dfout["PO4"] =dfin['solp']
    dfout["PTOTAL"]=dfout["PO4"]+dfin["sedp"]
    return dfout

def create_load_entry(classes = []):
    a = {}
    for cl in classes:
        a[cl] = dict(list(zip(substances, [0.0 for s in substances])))
    a.update({'TOTAL':dict(list(zip(substances, [0.0 for s in substances]))),'POINTSOURCE':dict(list(zip(substances, [0.0 for s in substances]))),'TRANSBOUNDARY':dict(list(zip(substances, [0.0 for s in substances])))})
    return a
def calc_load_total(load):
    for subst in load['TOTAL']:
        load['TOTAL'][subst] = 0.0
    for cl in load:
        if cl.upper() != 'TOTAL':
            for subst in load['TOTAL']:
                load['TOTAL'][subst] += load[cl][subst]

def ReadHRULoads(project, watershednamelist, startdate, enddate):
	print('Reading HRU loads')
	average_WB = {}
	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print('Reading HRU loads ', wshed.ProjectName())
			hrudata = get_hru_data_for_retention(wshed, startdate=startdate, enddate=enddate)
			if hrudata is not None:
				hruloads = hrudata.groupby(hrudata.index.get_level_values(1)).mean()
				for cment in wshed.catchments:
					for hru in cment.HRUs:
						average_WB[hru.id] = {}
						for subst in substances:
							average_WB[hru.id][subst] = hruloads.loc[hru.HRUnumWatershed, subst]
	return average_WB

def ReadRULoads(project, watershednamelist, startdate, enddate):
	ru_loads = {}
	print('Reading routing unit loads')
	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print('Reading routing unit loads ', wshed.ProjectName())
			ru_data = read_output.read_multiple(
				settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir,
				[OutputTypes.ru],
				frequency=OutputFrequencies.yr,
				startdate=startdate, enddate=enddate
				)
			if ru_data is not None and len(ru_data) > 0:
				ru_data = ru_filter(ru_data)
				ru_data = ru_data.groupby(ru_data.index.get_level_values(1)).mean()
				aquiferdata = read_output.read_multiple(
					settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir,
					[OutputTypes.aquifer],
					frequency=OutputFrequencies.yr,
					substance_pars=[('NO3', lambda x: x[('aquifer', 'no3gw')]),
									('PO4', lambda x: x[('aquifer', 'minp')])],
					startdate=startdate, enddate=enddate
					)
				aquiferdata = aquiferdata.mean()
				for cment in wshed.catchments:
					cmentarea = (cment.area + cment.externalarea) / 1e4
					ru_loads[cment.id] = {}
					for subst in substances:
						ru_loads[cment.id][subst] = ru_data.loc[cment.localsubbasinnr, subst]
					for source, substlist in [('NO3', ['NO3', 'NTOTAL']), ('PO4', ['PO4', 'PTOTAL'])]:
						for subst in substlist:
							ru_loads[cment.id][subst] = ru_loads[cment.id][subst] + aquiferdata.loc[
								(cment.localsubbasinnr, source)] * cmentarea
	return ru_loads

def ReadRecalls(project, watershednamelist, startdate, enddate):
	# read pointsource and transboundary loads
	daysperyear = (enddate - startdate).days / (enddate.year - startdate.year)
	ps_loads = {}
	transboundaryinlet_loads = {}
	print('Reading pointsource loads')
	for wID, wshed in project.watersheds.items():
		average_WB = {}
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print('Reading pointsource loads', wshed.ProjectName())
			df_recall = read_recall_rec(wshed)
			for cment in wshed.catchments:
				average_WB[cment.id] = {}
				for subst in substances:
					average_WB[cment.id][subst] = 0.0
				if df_recall is not None:
					for i, r in df_recall.iterrows():
						fn = r['file']
						# point sources
						if r['rec_typ'] == 2 and 'pt' in r['name']:
							if r['obj_typ'] == 'sdc':
								subbasinnr = int(r['obj_id'])
							else:
								print(r)
								raise
							if cment.localsubbasinnr == subbasinnr:
								df_ps = read_pointsource_file(wshed, fn, startdate, enddate)
								df_ps = ps_filter(df_ps)  # kg/day
								for subst in substances:
									average_WB[cment.id][subst] = df_ps[
																	  subst].mean() * daysperyear  # kg/day-> kg/year
						# transboundary inlets
						if r['rec_typ'] == 1 and 'transbinl' in r['name']:
							cmentid = int(r['name'].replace('transbinl', ''))
							if cment.id == cmentid:
								print(' Read transboundary inlet ', r['name'])
								df_ps = read_pointsource_file(wshed, fn, startdate, enddate)
								df_ps = ps_filter(df_ps)  # kg/day
								transboundaryinlet_loads[cment.id] = {}
								for subst in substances:
									transboundaryinlet_loads[cment.id][subst] = df_ps[
																					subst].mean() * daysperyear  # kg/day-> kg/year

		ps_loads.update(average_WB)

	return ps_loads, transboundaryinlet_loads

def ReadReachLoads(project, watershednamelist, startdate, enddate):
	total_reach_loads_out = {}
	for cment in project.catchments.values():
		total_reach_loads_out[cment.id] = {}
		for subst in substances:
			total_reach_loads_out[cment.id][subst] = 0.0

	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print('Reading reach, reservoir loads ', wshed.ProjectName())
			rchdata = read_output.read_multiple(
				settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir,
				[OutputTypes.channel],
				frequency=OutputFrequencies.yr,
				startdate=startdate, enddate=enddate)
			if rchdata is not None:
				rchdata = ch_out_filter(rchdata)
				rchdata = rchdata.groupby(rchdata.index.get_level_values(1)).mean()
			rsvdata = read_output.read_multiple(
				settings.setupsDir + wshed.ProjectName() + "/" + settings.defaultCaseSubDir,
				[OutputTypes.reservoir],
				frequency=OutputFrequencies.yr,
				startdate=startdate, enddate=enddate)
			if rsvdata is not None:
				rsvdata = reservoir_out_filter(rsvdata)
				rsvdata = rsvdata.groupby(rsvdata.index.get_level_values(1)).mean()

			resmap = result_processing.getReservoirIdMap(wshed)

			for cment in wshed.catchments:
				total_reach_loads_out[cment.id] = {}
				rsvnr = resmap.get(cment.localsubbasinnr, None)
				for subst in substances:
					v = None
					if rchdata is not None and cment.localsubbasinnr in rchdata.index:
						v = rchdata.loc[cment.localsubbasinnr, subst]
					if rsvnr is not None:
						if rsvdata is not None and rsvnr in rsvdata.index:
							v = rsvdata.loc[rsvnr, subst]
					if v is None:
						print('WARNING:', wshed.ProjectName(), cment.id, cment.localsubbasinnr)
					total_reach_loads_out[cment.id][subst] = v
	return total_reach_loads_out

def PrepareCatchmentLoads(project, hruloads, ru_loads, ps_loads,transboundaryinlet_loads):
	# catchment loads from hru loads per landuse class
	# correction to ru_loads according to ratio between loads from ru and sum of loads from hru
	ap_classes = set()
	catchment_loads = {}
	for cment in project.catchments.values():
		extmult = cment.externalarea / (cment.externalarea + cment.area)
		catchment_loads[cment.id] = create_load_entry()
		substance_coeffs = {subst: 1.0 for subst in substances}
		if cment.id in ru_loads:
			total_hru_loads = {subst: 0.0 for subst in substances}
			for hru in cment.HRUs:
				area = hru.area / cment.totHRUArea * (cment.area + cment.externalarea)
				for subst in substances:
					v = hruloads[hru.id][subst] * area / 1e4  ## kg/year
					total_hru_loads[subst] += v
			ru_loads_catchment = ru_loads[cment.id]
			for subst in substances:
				# delivery ratios
				if total_hru_loads[subst] > 0.0:
					substance_coeffs[subst] = ru_loads_catchment[subst] / total_hru_loads[subst]

		cltb = catchment_loads[cment.id].get('TRANSBOUNDARY')
		for hru in cment.HRUs:
			area = hru.area / cment.totHRUArea * (cment.area + cment.externalarea)
			luclass = project.mgtproj.data[hru.landuse.code].luclass.upper()
			ap_classes.add(luclass)
			cl = catchment_loads[cment.id].get(luclass)
			if cl == None:
				catchment_loads[cment.id][luclass] = {}
				cl = catchment_loads[cment.id].get(luclass)
				for subst in substances:
					cl[subst] = 0.0
			if hru.id in hruloads:
				for subst in substances:
					v = hruloads[hru.id][subst] * area / 1e4  ## kg/year
					v = v * substance_coeffs[subst]
					cl[subst] += (1 - extmult) * v
					cltb[subst] += extmult * v
	# fill pointsource loads
	for cment in project.catchments.values():
		if cment.id in ps_loads:
			for subst in substances:
				catchment_loads[cment.id]['POINTSOURCE'][subst] = ps_loads[cment.id][subst]
	## direct transboundary inflow through inlets
	for cmentid, v in transboundaryinlet_loads.items():
		for subst in substances:
			catchment_loads[cmentid]['TRANSBOUNDARY'][subst]+=v[subst]

	## total loads from catchment
	for cment in project.catchments.values():
		calc_load_total(catchment_loads[cment.id])

	return catchment_loads, ap_classes

def GetRetention(project, total_reach_loads_out, catchment_loads):
	total_reach_loads_in = {}
	for cment in project.catchments.values():
		total_reach_loads_in[cment.id] = {}
		for subst in substances:
			total_reach_loads_in[cment.id][subst] = 0.0
	for cment in project.catchments.values():
		cto = cment.catchmentTo()
		if cto != None:
			for subst in substances:
				total_reach_loads_in[cto.id][subst] += total_reach_loads_out[cment.id][subst]
		elif cment.segment.outletTo != None:
			for wt in cment.segment.outletTo.transfersto:
				for subst in substances:
					if total_reach_loads_out[cment.id][subst] is None:
						print(cment.watershed.ProjectName())
					# if wt.segmentTo.catchment.id==1000048:
					#    print(cment.id, wt.multiplier, total_reach_loads_out[cment.id]['NO3']*wt.multiplier)
					total_reach_loads_in[wt.segmentTo.catchment.id][subst] += total_reach_loads_out[cment.id][
																				  subst] * wt.multiplier
## calculate total per subbasin relative retention
	retention = {}
	for cment in project.catchments.values():
		retention[cment.id]={}
		for subst in substances:
			qin = total_reach_loads_in[cment.id][subst]+catchment_loads[cment.id]['TOTAL'][subst]
			if qin>0.0:
				retention[cment.id][subst]=total_reach_loads_out[cment.id][subst]/qin
			else:
				retention[cment.id][subst]=1.0
	return retention


def PropagateLoads(project, ap_classes, retention, catchment_loads):
	import copy
	reach_loads_out = {}
	for cment in project.catchments.values():
		reach_loads_out[cment.id] = create_load_entry(ap_classes)

	sum_catchment_loads = {}
	for cment in project.catchments.values():
		sum_catchment_loads[cment.id] = create_load_entry(ap_classes)

	def _propagateLoads(cment, loads, origloads):
		for cl in loads:
			for subst in loads[cl]:
				loads[cl][subst] *= retention[cment.id][subst]
				reach_loads_out[cment.id][cl][subst] += loads[cl][subst]
				sum_catchment_loads[cment.id][cl][subst] += origloads[cl][subst]

		cto = cment.catchmentTo()

		if cto != None:
			_propagateLoads(cto, loads, origloads)  ## recurse to receiving catchment
		elif cment.segment.outletTo != None:
			for wt in cment.segment.outletTo.transfersto:
				branchloads = copy.deepcopy(loads)
				for cl in loads:
					for subst in loads[cl]:
						branchloads[cl][subst] *= wt.multiplier
				branchloads1 = copy.deepcopy(origloads)
				for cl in loads:
					for subst in loads[cl]:
						branchloads1[cl][subst] *= wt.multiplier
				_propagateLoads(wt.segmentTo.catchment, branchloads, branchloads1)

	for cment in project.catchments.values():
		loads = copy.deepcopy(catchment_loads[cment.id])
		_propagateLoads(cment, loads, catchment_loads[cment.id])  ## recursively propagate load downstream

	return sum_catchment_loads, reach_loads_out


def CalculateRetention(project, ap_classes, reach_loads_out, catchment_loads, sum_catchment_loads):
	## calc per catchment retention in reaches
	reach_retention = {}
	for cment in project.catchments.values():
		reach_retention[cment.id] = create_load_entry(ap_classes)

	for cment in project.catchments.values():
		for cl in reach_loads_out[cment.id]:
			for subst in substances:
				## outflow
				reach_retention[cment.id][cl][subst] -= reach_loads_out[cment.id][cl][subst]
		## catchment loads
		for cl in catchment_loads[cment.id]:
			for subst in substances:
				reach_retention[cment.id][cl][subst] += catchment_loads[cment.id][cl][subst]
	## inflows
	for cment in project.catchments.values():
		cto = cment.catchmentTo()
		if cto != None:
			for cl in reach_loads_out[cment.id]:
				for subst in substances:
					reach_retention[cto.id][cl][subst] += reach_loads_out[cment.id][cl][subst]
		elif cment.segment.outletTo != None:
			for wt in cment.segment.outletTo.transfersto:
				for cl in reach_loads_out[cment.id]:
					for subst in substances:
						reach_retention[wt.segmentTo.catchment.id][cl][subst] += reach_loads_out[cment.id][cl][
																					 subst] * wt.multiplier

	## calculate summary retention
	sum_retention = {}
	for cment in project.catchments.values():
		sum_retention[cment.id] = create_load_entry(ap_classes)

	for cment in project.catchments.values():
		for cl in reach_loads_out[cment.id]:
			for subst in substances:
				## outflow
				sum_retention[cment.id][cl][subst] -= reach_loads_out[cment.id][cl][subst]
		## catchment loads
		for cl in sum_catchment_loads[cment.id]:
			for subst in substances:
				sum_retention[cment.id][cl][subst] += sum_catchment_loads[cment.id][cl][subst]

	return reach_retention, sum_retention

## grouping and normalizing riverine and catchment load apportionment
ap_group_def = {
"AGRICULTURAL":"AGRICULTURAL",
"PASTURE":"AGRICULTURAL",
"FOREST":"BACKGROUND",
"BARREN":"BACKGROUND",
"WETLAND":"BACKGROUND",
"WATER":"BACKGROUND",
"URBAN":"STORMWATER",
"POINTSOURCE":"POINTSOURCE",
"TRANSBOUNDARY":"TRANSBOUNDARY"
}


def GroupLoads(project, loads, ap_group_def):
	"""
	grouping of detailed load classes to aggregate classes
	"""
	ap_groups = set()
	for v in ap_group_def.values():
		ap_groups.add(v)

	normalized_loads = {}
	for cment in project.catchments.values():
		normalized_loads[cment.id] = {}
		for gr in ap_groups:
			normalized_loads[cment.id][gr]={}
			for subst in substances:
				normalized_loads[cment.id][gr][subst]=0.0
		normalized_loads[cment.id]['TOTAL']={}
		for subst in substances:
			normalized_loads[cment.id]['TOTAL'][subst]=0.0

	for cment in project.catchments.values():
		for cl, gr in ap_group_def.items():
			for subst in substances:
				cll = loads[cment.id].get(cl)
				if cll!=None:
					normalized_loads[cment.id][gr][subst]+=cll[subst]
		for gr in ap_groups:
			for subst in substances:
				normalized_loads[cment.id]['TOTAL'][subst]+=normalized_loads[cment.id][gr][subst]

	return normalized_loads

def loads_to_dataframe(x):
    data = {}
    for cid, rec in x.items():
        r = {}
        for k, d in rec.items():
            for subst, val in d.items():
                r[subst+'_'+k] = val
        data[cid] = r
    df = pd.DataFrame(data).T
    df.index.name='CATCHMENTID'
    return df


class ApportionmentOutput:
	def __init__(self, project):
		self.project = project
	def GroupLoads(self, ap_group_def):
		normalized_reach_loads = GroupLoads(self.project, self.reach_loads, ap_group_def)
		normalized_catchment_loads = GroupLoads(self.project, self.catchment_loads, ap_group_def)
		normalized_retention = GroupLoads(self.project, self.reach_retention, ap_group_def)
		normalized_sum_catchment_loads = GroupLoads(self.project, self.sum_catchment_loads, ap_group_def)
		normalized_sum_retention = GroupLoads(self.project, self.sum_retention, ap_group_def)
		output = ApportionmentOutput(self.project)
		output.reach_loads = normalized_reach_loads
		output.catchment_loads = normalized_catchment_loads
		output.reach_retention = normalized_retention
		output.sum_catchment_loads = normalized_sum_catchment_loads
		output.sum_retention = normalized_sum_retention
		return output

	def OutputXls(self, filename):
		sheets = [(self.reach_loads, 'aportionment'),
				  (self.catchment_loads, 'catchmentloads'),
				  (self.reach_retention, 'retention'),
				  (self.sum_catchment_loads, 'sumloads'),
				  (self.sum_retention, 'sumretention')]
		if not os.path.exists(os.path.dirname(filename)):
				os.makedirs(os.path.dirname(filename))
		writer = pd.ExcelWriter(filename, engine='xlsxwriter')
		for loads, sheet in sheets:
			df = loads_to_dataframe(loads)
			df.to_excel(writer, sheet_name=sheet)
		writer.save()



def CalculateApportionment(project, watershednamelist,  startyear=None, endyear=None, ):
	startdate = datetime.datetime(settings.SimulationPeriod["IYR"] + settings.SimulationPeriod["NYSKIP"], 1,
								  1) if startyear is None else datetime.datetime(startyear, 1, 1)
	enddate = datetime.datetime(settings.SimulationPeriod["IYR"] + settings.SimulationPeriod["NBYR"], 1,
								1) if endyear is None else datetime.datetime(endyear + 1, 1, 1)

	hruloads = ReadHRULoads(project, watershednamelist, startdate, enddate)
	#import pickle
	#with open(r'e:\SWAT\swat_lt\Projects\Setup_2020_coarse\GIS\apportionment\hruloads.pickle', 'rb') as f:
	#    hruloads=pickle.load(f)	
	
	ru_loads =  ReadRULoads(project, watershednamelist, startdate, enddate)
	ps_loads, transboundaryinlet_loads = ReadRecalls(project, watershednamelist, startdate, enddate)
	catchment_loads, ap_classes = PrepareCatchmentLoads(project, hruloads, ru_loads, ps_loads, transboundaryinlet_loads)

	total_reach_loads_out = ReadReachLoads(project, watershednamelist, startdate, enddate)

	retention  = GetRetention(project, total_reach_loads_out, catchment_loads)

	sum_catchment_loads, reach_loads_out  = PropagateLoads(project, ap_classes, retention, catchment_loads)
	reach_retention, sum_retention = CalculateRetention(project, ap_classes, reach_loads_out, catchment_loads, sum_catchment_loads)

	output = ApportionmentOutput(project)
	output.reach_loads = reach_loads_out
	output.catchment_loads = catchment_loads
	output.reach_retention = reach_retention
	output.sum_catchment_loads = sum_catchment_loads
	output.sum_retention = sum_retention

	groupedOutput = output.GroupLoads(ap_group_def)

	return output, groupedOutput




