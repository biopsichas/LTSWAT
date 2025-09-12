# -*- coding: utf-8 -*-
"""
Created on Mon Jun 09 09:11:49 2014
routines for comparing the calculated and measured discharge and WQ data
including assignment of measurement stations to subbasins,
calculation of NSE, PBIAS
@author: Juris
"""
import os, sys
import math
import datetime
import numpy
import PG_helper
import common
import settings
import observations
from common import ranges
import read_output
from collections import namedtuple
import shapely.geometry
import shapely.ops
import pandas as pd
import sqliteSetup

import geopandas as gpd
import pandas as pd
import numpy as np

def create_station_featureclass(obsfilename,featureclass):
	"""
	function creates featureclass corresponding to obs object of type observations.TObservationData
	"""
	print("Assigning catchments to measurement stations in ", os.path.splitext(obsfilename)[0]+'.sta')
	obs = observations.TObservationData()
	obs.ReadStations(os.path.splitext(obsfilename)[0]+'.sta')
	sql=f"Create schema if not exists {featureclass[0]}"
	PG_helper.executeSQL(sql)

	## insert stations into point featureclass
	rows=[]
	for sta in obs.stations.values():
		row={}
		row["shape"]= shapely.geometry.Point(sta.x, sta.y)
		row[settings.OBS_FIELD_STAID]= sta.id
		row[settings.OBS_FIELD_STANAME]= sta.name
		rows.append(row)

	gdf = gpd.GeoDataFrame(rows, geometry='shape', crs=f"EPSG:{settings.CoordSyst.DefaultProj}")
	fn=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	gdf[fn]=None
	gdf[fn]=gdf[fn].astype(pd.Int64Dtype())
	fn="is_reservoir"
	gdf[fn]=None
	gdf[fn]=gdf[fn].astype(pd.Int64Dtype())
	PG_helper.gdf_to_postgis(gdf, *featureclass)

	## determine station->catchment correspondance
	fn = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	tbln=PG_helper.getCompleteTableName(featureclass)
	catch_tbln = PG_helper.getCompleteTableName(settings.CatchmentFile)
	sql=f"""update {tbln} set {fn} = c.{fn} from (select {fn}, shape from {catch_tbln}) as c where ST_Within({tbln}.shape, c.shape)"""
	PG_helper.executeSQL(sql)

def assign_measurement_stations():
	"""
	function prepares table of measurment station correspondance to subbasins by coordinates
	"""
	create_station_featureclass(settings.Q_DATA,settings.Q_STATIONS_CATCHMENTS)
	create_station_featureclass(settings.WQ_DATA,settings.WQ_STATIONS_CATCHMENTS)

def measurement_station_areas(project):
	"""
	function prepares table of areas at measurement stations.
	field staarea represents area of station given in .sta file (km^2)
	field modarea_dn represents total area at outflow of modelling catchment (km^2)
	field modarea_up represents total area at inflow of modelling catchment (km^2)
	field modarea represents total area at [interpolated] position of station on a main channel (modarea_up<=modarea<=modarea_dn)
	project is object of type cathcments.Tproject
	catchments must be read, function calculateCatchmentTotalArea is called insinde this function
	station_catchment relations must be previously calculated by function assign_measurement_stations
	"""
	def add_areas(obsfilename, featureclass, manual_assignment_table):
		print("Finding measurement station catchment areas for ", os.path.splitext(obsfilename)[0]+'.sta')

		obs = observations.TObservationData()
		obs.ReadStations(os.path.splitext(obsfilename)[0]+'.sta')
## read manual station assignment overrides			
		overrides = {}
		try: 
			df_manual = PG_helper.readWholeTable(manual_assignment_table)
			for r in df_manual.itertuples():
				overrides[getattr(r, settings.OBS_FIELD_STAID.lower())]=(
														getattr(r, settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower()),
														getattr(r,'modarea'),
														getattr(r,'is_reservoir'))
		except:
			print(f'Warning manual station override table {manual_assignment_table} does not exist!')
		gdf = PG_helper.readWholeTable(featureclass, geomColumn='shape')
		gdf['staarea']=pd.NA
		gdf['modarea_dn']=pd.NA
		gdf['modarea_up'] = pd.NA
		gdf['modarea'] = pd.NA
		for r in gdf.itertuples():
			i = r[0]
			cid =getattr(r,settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])
			staid = getattr(r,settings.OBS_FIELD_STAID)
			sta = obs.stations.get(staid)
			if sta != None:
				gdf.at[i,'staarea'] = sta.area
				print("Station:", sta.id, sta.name)
			cment = project.catchments.get(cid)
			modarea_dn = None
			modarea_up = None
			modarea = None
			override = overrides.get(staid)
			if override is not None:
				cid, modarea_override, is_reservoir = override
				if cid is not None:
					cment = project.catchments.get(cid)
			if cment != None:
				print("Catchment:", cment.id, " in ", cment.watershed.ProjectName())
				modarea_dn = cment.totalarea / 1e6
				modarea_up = (cment.totalarea - cment.area) / 1e6
				if sta != None:
					print("Area for station:", sta.name)
					## try to split the river segment into two by measurement station position
					segmentshape = cment.GetSegmentShape()
					if segmentshape is not None:
						length = segmentshape.length  ## this should be called here, after split_lines segmentshape.length is not defined and I do not know why Also I do not understand differece between "describe geometry object" and geometry objects in arcpy
						## determine direction of polyline, comparing it to the direction of flow that are defined by nodeTo and nodeFrom data of river segment
						polystartP, polyendP = segmentshape.boundary
						#						print "polystart:",polystartP
						#						print "polyend:",polyendP
						nodefromP = cment.segment.nodeFrom.shape
						#						print "nodefrom:", nodefromP
						# maybe this test redundant, should be all segments in flow direction (?)
						diststart = (nodefromP.x - polystartP.x) ** 2 + (nodefromP.y - polystartP.y) ** 2
						distend = (nodefromP.x - polyendP.x) ** 2 + (nodefromP.y - polyendP.y) ** 2
						if diststart < distend:
							print("Polyline direction straight")
						else:
							print("Polyline direction reverse")
						p = shapely.geometry.Point(sta.x, sta.y)
						p0 = shapely.ops.nearest_points(segmentshape, p)[0]
						reldist = -1.0
						if p0.distance(polystartP)<1:
							reldist = 0.0
						elif p0.distance(polyendP)<1:
							reldist = 1.0
						else:
							split_lines = shapely.ops.split(shapely.ops.snap(segmentshape, p0, tolerance=1),p0)
						#print(len(split_lines), p, p0, split_lines.wkt)
							if len(split_lines) > 1:
							#print(split_lines[0].length, split_lines[1].length, length)
								reldist = split_lines[0].length / length
						if diststart > distend:  ## reverse direction of polyline comparing to direction of flow
							reldist = 1 - reldist
						if reldist >= 0.0 and reldist <= 1.0:
							print("Segment relative distance ", reldist)
							modarea = (1 - reldist) * modarea_up + reldist * modarea_dn
						else:
							print("WARNING: error calculating segment relative distance")
			## apply overrides
			override = overrides.get(staid)
			if override is not None:
				cid, modarea_override, is_reservoir = override
				if cid is not None:
					cment = project.catchments.get(cid)
					if cment is not None:
						gdf.loc[i, settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]] = cid
				# 		print("Manual relocation:", cment.id, " in ", cment.watershed.ProjectName())
				# 		modarea_dn = cment.totalarea / 1e6
				# 		modarea_up = (cment.totalarea - cment.area)/1e6
				if modarea_override is not None:
					print("Manual station area override")
					modarea = modarea_override
				if is_reservoir is not None:
					print("Station relocated before reservoir")
					gdf.loc[i,'is_reservoir'] = is_reservoir
			print(sta.name, modarea, modarea_up, modarea_dn)
			gdf.loc[i, 'modarea'] = modarea
			gdf.loc[i, 'modarea_dn'] = modarea_dn
			gdf.loc[i, 'modarea_up'] = modarea_up
			print("---------------------------------------------")

		PG_helper.gdf_to_postgis(gdf, *featureclass)
		del obs
			
	project.calculateCatchmentTotalArea()
	add_areas(settings.Q_DATA, settings.Q_STATIONS_CATCHMENTS, settings.Q_STATIONS_MANUAL)
	add_areas(settings.WQ_DATA, settings.WQ_STATIONS_CATCHMENTS, settings.WQ_STATIONS_MANUAL)


def read_catchment_station_featureclass(featureclass):
	"""
	reads stations from featureclass into dictionary catchmentID:[stationIDList]
	"""
	sta={}
	df = PG_helper.readWholeTable(featureclass)
	doareamultiplier = "modarea" in df.columns and  "modarea_dn" in df.columns
	overrideReservoir = "is_reservoir" in df.columns
	for r in df.itertuples():
		i = r[0]
		cid = getattr(r,settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])
		staid = getattr(r,settings.OBS_FIELD_STAID)
## find station area multipliers
		mult = 1.0
		if doareamultiplier:
			area_dn = getattr(r,'modarea_dn')
			area_station = getattr(r,'modarea')
			if not pd.isnull(area_dn) and not pd.isnull(area_station):
				mult = area_station / area_dn ## multiplier equals to ratio of station area to area at downstream of catchment
		reservoir_flag = None
		if overrideReservoir:
			reservoir_flag = getattr(r,"is_reservoir")
		cment = sta.get(cid)
		if cment == None:
			cment = []
			sta[cid] = cment
		cment.append((staid, mult, reservoir_flag))
	return sta

def watershed_station_list(wshed, ca_sta_list):
	"""
	prepares station list belonging to watershed (wshed:catchments.TWatershed) from
	ca_sta_list as returned by function read_catchment_station_featureclass
	"""
	wsh_sta_list = []
	for cment in wshed.catchments:
		csta = ca_sta_list.get(cment.id)
		if csta != None:
			for staid in csta: ## staid tuple staid[0] - station id, staid[1] - station area multiplier
				wsh_sta_list.append([staid[0], cment.localsubbasinnr, staid[1], staid[2]])
	return wsh_sta_list
#####################################################################################################
#####################################################################################################
def AddObsWQLoadColumns(wqobstable):
	origcol = [col for col in wqobstable.Columns]
	for col in origcol:
		if col.Name[1] != "Flow":
#			print col.Name
			qcol = wqobstable.getCol((col.Name[0],"Flow"))
			if qcol != None:
				newcolname = (col.Name[0],"Q-"+col.Name[1])
				wqobstable.addColumn(datatype=float, name=newcolname)
				for i in range(len(qcol.Data)):
					if qcol.Data[i] != None and col.Data[i] != None:
						wqobstable.replaceRowDict(i, {newcolname:qcol.Data[i]*col.Data[i]})
					else:	
						wqobstable.replaceRowDict(i, {newcolname:None})
	
	
def obs_statistics(obs):
	"""
	function determines observation range and statistical parameters
	function could be method of observations.TObservationData
	return value contains count of observation points by station, observation type and year
	"""
	stat = {}
	for sta in obs.stations.values():
		stat[sta.id] = {}
		for otype in obs.columns:
			stat[sta.id][otype] = {}
		for dt,line in sta.observations.items():
			yy = dt.year
			for otype in obs.columns:
				val = line.get(otype)
				if val != None:
					yc = stat[sta.id][otype].get(yy)
					if yc == None:
						stat[sta.id][otype][yy] = 0
					stat[sta.id][otype][yy] += 1
	return stat

def print_statistics(obs, yearthreshold = 180):
	v = obs_statistics(obs)
	l = ["STAID","STANAME"]
	for otype in obs.columns:
		l.append(otype)
	print("\t".join(l))
	for staid, sta in obs.stations.items():
		l = [str(staid), sta.name]
#		for otype in obs.columns:	
#			l.append()
		vd = v.get(staid)
		for otype in obs.columns:
			if vd != None:
				vt = vd.get(otype)
				if vt != None:
#					yrange = ranges(sorted([k for k in vt.iterkeys() if vt[k] > yearthreshold]))
#					l.append(",".join([str(yr[0])+"-"+str(yr[1]) if yr[1] > yr[0] else str(yr[0]) for yr in yrange]))
					l.append(str(sum([n for n in vt.values()])))
				else:
					l.append("")
			else:
				l.append("")
		print("\t".join(l))

model_output_substances = ["Q","NO3","QNO3","NTOT","QNTOT", "PO4", "QPO4", "PTOT", "QPTOT","NORG","PORG"]
model_reach_callback = [lambda a:a['flo_out'], # Q
						lambda a:np.where(a['flo_out']>0.0, a['no3_out']/a['flo_out']*1e3/86400.0,np.nan), ## NO3 - mg/l
						lambda a:a['no3_out']*1e3/86400.0,   ## QNO3 g/sec
                        lambda a:np.where(a['flo_out']>0.0,(a['no3_out']+a['nh3_out']+a['no2_out']+a['orgn_out'])/a['flo_out']*1e3/86400.0 ,np.nan),  ## NTOT -mg/l
                        lambda a:(a['no3_out']+a['nh3_out']+a['no2_out']+a['orgn_out'])*1e3/86400.0,  # QNTOT - g/s
                        lambda a:np.where(a['flo_out']>0.0, a['solp_out']/a['flo_out']*1e3/86400.0, np.nan), ## PO4 - mg/l
						lambda a:a['solp_out']*1e3/86400.0, ## QPO4 - g/sec
                        lambda a:np.where(a['flo_out']>0.0,(a['solp_out']+a['sedp_out'])/a['flo_out']*1e3/86400.0, np.nan), # PTOT - mg/l
                        lambda a:(a['solp_out']+a['sedp_out'])*1e3/86400.0,  # QPTOT - g/sec
						lambda a:np.where(a['flo_out']>0.0, a['orgn_out']/a['flo_out']*1e3/86400.0, np.nan), # N-org mg/l
						lambda a:np.where(a['flo_out']>0.0, a['sedp_out']/a['flo_out']*1e3/86400.0, np.nan) # P-org mg/l
						]
model_reach_pars = list(zip(model_output_substances, model_reach_callback))

# SWAT+ outputs flo_out for reservoirs in m^3/day, contrary to reaches, where it outputs in m^3/s!!!!!!!!!!!
model_res_callback = [lambda a:a['flo_out']/86400.0, # Q
						lambda a:np.where(a['flo_out']>0.0, a['no3_out']/a['flo_out']*1e3,np.nan), ## NO3 - mg/l
						lambda a:a['no3_out']*1e3/86400.0,   ## QNO3 g/sec
                        lambda a:np.where(a['flo_out']>0.0,(a['no3_out']+a['nh3_out']+a['no2_out']+a['orgn_out'])/a['flo_out']*1e3 ,np.nan),  ## NTOT -mg/l
                        lambda a:(a['no3_out']+a['nh3_out']+a['no2_out']+a['orgn_out'])*1e3/86400.0,  # QNTOT - g/s
                        lambda a:np.where(a['flo_out']>0.0, a['solp_out']/a['flo_out']*1e3, np.nan), ## PO4 - mg/l
						lambda a:a['solp_out']*1e3/86400.0, ## QPO4 - g/sec
                        lambda a:np.where(a['flo_out']>0.0,(a['solp_out']+a['sedp_out'])/a['flo_out']*1e3, np.nan), # PTOT - mg/l
                        lambda a:(a['solp_out']+a['sedp_out'])*1e3/86400.0,  # QPTOT - g/sec
						lambda a:np.where(a['flo_out']>0.0,a['orgn_out']/a['flo_out']*1e3, np.nan), # N-org mg/l
						lambda a:np.where(a['flo_out']>0.0,a['sedp_out']/a['flo_out']*1e3, np.nan) # P-org mg/l
						]
model_res_pars =   list(zip(model_output_substances, model_res_callback))																								
obs_output = ["Q","NO3-N","Q-NO3-N","N total","Q-N total","PO4-P","Q-PO4-P","P total","Q-P total", "N-Org", "P-Org"]
model_obs_map = dict(list(zip(model_output_substances, obs_output)))


#modeled_substances = ["Q", "SS", "BOD7","NO3","NO2","NH4","NORG","PO4","PORG", "QWQ"]
#reach_res_positions= [6  , 10  ,    27 ,  17 ,  21 ,  19 ,   13 ,  23 ,   15 , 6]
#reach_res_mult     = [1.0 , 1e3*1e3/86400.0,  1e3/86400.0 ,  1e3/86400.0 ,  1e3/86400.0 ,  1e3/86400.0 ,   1e3/86400.0 ,  1e3/86400.0 ,   1e3/86400.0 , 1.0]
#res_res_positions  = [5  , 10  ,    None ,  19 ,  22 ,  25 ,   13 ,  28 ,   16 , 5]
#reach_pars = zip(modeled_substances, reach_res_positions, reach_res_mult)
#rsv_pars = zip(modeled_substances, res_res_positions, reach_res_mult)
#obs_fields = ["Q", "SS", "BOD7", "NO3-N", "NO2-N", "NH4-N", "N-Org", "PO4-P", "P-Org", "Flow"]
#mod_obs_fieldmap = dict(zip(modeled_substances, obs_fields))





def find_calval_periods(data, calibration_fraction = 2.0/3.0, calibrationthreshold = 60, fullyears = False):
	"""
	function returns calibration/validation time periods
	data - tableofcolumn.TTable object with "Date" column present
	calibration_fraction - fraction of observations to be allocated for calibrations
	calibrationthreshold - number of observation points for calibration to be active
	fullyears - boolean flag to have full calendar years as cal/val periods
	function returns tuple, first parameter - list of calibration date intervals, second - list of validation date intervals
	third parameter number of observations, fourth parameter - number of observations for calibration
	"""
	dates = data.getCol("Date")
	result = {}
	if dates != None:		
		for col in data.Columns:
			calibration = []
			validation = []
			if col != dates:
				no_none_data_indexes = [i for i in range(data.rowCount()) if col.Data[i] != None]
				years_with_data = set()
				
				datacount = len(no_none_data_indexes) ## count of data entries
				calcount = int(calibration_fraction * datacount) if datacount >= calibrationthreshold else 0 ## count of calibration entries
#				print datacount,calcount
				if datacount > 0:
					if calcount == datacount:
						if not fullyears:
							calibration.append((dates.Data[no_none_data_indexes[0]],dates.Data[no_none_data_indexes[datacount-1]]))
						else:	
							calibration.append((datetime.datetime(dates.Data[no_none_data_indexes[0]].year,1,1,0,0),
                                               datetime.datetime(dates.Data[no_none_data_indexes[datacount-1]].year+1,1,1,0,0)))
					else:	
						if not fullyears:
		                   ## calibration period is at the beginning and end, validation in the middle						
							idiv = (0, int(calcount/2),datacount-1-int(calcount/2), datacount-1) ## period divisions
							## first calibration period
							if idiv[1] > idiv[0]:
								calibration.append((dates.Data[no_none_data_indexes[idiv[0]]],dates.Data[no_none_data_indexes[idiv[1]-1]]))
						    ## validation period
							validation.append((dates.Data[no_none_data_indexes[idiv[1]]],dates.Data[no_none_data_indexes[idiv[2]]]))	
							## second calibration period	
							if idiv[2] < idiv[3]:
								calibration.append((dates.Data[no_none_data_indexes[idiv[2]+1]],dates.Data[no_none_data_indexes[idiv[3]]]))
						else:
							for i in no_none_data_indexes:
								years_with_data.add(dates.Data[i].year)
							years = [y for y in sorted(years_with_data)]
							n = len(years)
							ncal = int(calibration_fraction * n) if datacount >= calibrationthreshold else 0 
							nval = n - ncal
							ncal1 = int(round((n - nval)/2))
							if ncal1 > 0:
								calibration.append((datetime.datetime(years[0],1,1,0,0),
                                                    datetime.datetime(years[ncal1-1],12,31,0,0)))
							validation.append((datetime.datetime(years[ncal1],1,1,0,0),
                                                datetime.datetime(years[ncal1+nval-1],12,31,0,0)))
							if n - ncal1 - nval > 0:
								calibration.append((datetime.datetime(years[ncal1+nval],1,1,0,0),
                                                    datetime.datetime(years[n-1],12,31,0,0)))
																																									
								
							
				result[col.Name] = Tcalvalperiod(calibration, validation, datacount, calcount)
#				print col.Name, result[col.Name]
	else:
		print("find_calval_periods Date column missing!!!")
	return result
def create_calval_info(obs, yearthreshold = 4, calibrationthreshold = 60, startyear = None, endyear = None, calibration_fraction = 2.0/3.0, fullyears = False):
	"""
	returns calval info dictionary for each station id in obs
	info for each (station, substance) combination contains:
	1.Total number of records
	2.Ranges of years with measurements  (year count if number of measurements in this year is >= yearthreshold)
	3.List of date ranges for calibration period
	4.List of date ranges for validation period
	input parameters:
	obs : observations.TObservationData object
	calibrationthreshold - how many observations should be present to consider separate calibration/validation preiods
	startyear, endyear - years of period start and end
	calibration_fraction - how large part of data to assign to calibration period
	fullyears - boolean flag to have full calendar years as cal/val periods
	"""
	stat = {}
	for sta in obs.stations.values():
		stat[sta.id] = {}
		for subst in obs.columns:
			data = obs.export_table(station_id_list=[sta.id], column_list=[subst],
                         startdate=datetime.datetime(startyear, 1, 1),
                         enddate=datetime.datetime(endyear, 12, 31))																								
			calval = find_calval_periods(data, calibrationthreshold=calibrationthreshold, calibration_fraction = calibration_fraction, fullyears = fullyears)	
			stat[sta.id][subst] = calval.get((sta.id, subst))
	return stat

def testInPeriods(t, periods):
	inside = False
	for i in range(len(periods)):
		if t>=periods[i][0] and t<=periods[i][1]:
			inside = True
			break
	return inside

def get_obs_calc_comparison(obsdates, obsvalues, calcdates, calcvalues, periods):
	"""
	function calculates observed versus calculated statistical parameters 
	
	"""

## get common dates
	dateset = set([obsdates[i] for i in range(len(obsdates)) if obsvalues[i] != None]).intersection(
		set([calcdates[i] for i in range(len(calcdates)) if calcvalues[i] != None and not np.isnan(calcvalues[i])]))
	obsdict = dict(list(zip(obsdates,obsvalues)))
	calcdict = dict(list(zip(calcdates,calcvalues)))
	result = Tmutualstat()
	for dt in sorted(dateset):
		if testInPeriods(dt, periods):
			v1 = obsdict[dt]
			v2 = calcdict[dt]
			result.stat1.count +=1
			result.stat2.count +=1
			result.stat1.average += v1
			result.stat2.average += v2
			result.stat1.stdev += v1*v1
			result.stat2.stdev += v2*v2
			result.corrcoef += v1*v2
##	print result
	if result.stat1.count > 0:
		result.stat1.average /= result.stat1.count
		result.stat2.average /= result.stat2.count
		result.stat1.stdev /= result.stat1.count
		result.stat2.stdev /= result.stat2.count
		result.corrcoef /= result.stat1.count
		D1 = (result.stat1.stdev - result.stat1.average*result.stat1.average)
		result.nse = 1 - (result.stat1.stdev - 2 * result.corrcoef + result.stat2.stdev)/ D1 if D1 > 0.0 else -1e10
		result.stat1.stdev = math.sqrt(result.stat1.stdev - result.stat1.average*result.stat1.average)
		result.stat2.stdev = math.sqrt(result.stat2.stdev - result.stat2.average*result.stat2.average)
		a = result.stat1.stdev * result.stat2.stdev		
		result.corrcoef = (result.corrcoef-result.stat1.average * result.stat2.average)/a if a>0.0 else 0.0
		result.r2 = result.corrcoef * result.corrcoef
		result.pbias = (result.stat2.average - result.stat1.average) / (result.stat1.average) if abs(result.stat1.average) > 0.0 else 0.0
	
	



## calculate statistical averages
	for i in range(len(obsdates)) :
		dt = obsdates[i]
		if testInPeriods(dt , periods):
			v = obsvalues[i]
			if v!=None:
				result.stat1.totcount +=1
				result.stat1.totave +=v
				mon = dt.month
				result.stat1.monthlyave[mon] += v
				result.stat1.monthlycount[mon] += 1
	for i in range(len(calcdates)) :
		dt = calcdates[i]
		if testInPeriods(dt , periods):
			v = calcvalues[i]
			if v!=None and not np.isnan(v):
				result.stat2.totcount +=1
				result.stat2.totave +=v
				mon = dt.month
				result.stat2.monthlyave[mon] += v
				result.stat2.monthlycount[mon] += 1
	if result.stat1.totcount>0:
		result.stat1.totave /=result.stat1.totcount
	if result.stat2.totcount>0:
		result.stat2.totave /=result.stat2.totcount
	for m in range(1,13):
		if result.stat1.monthlycount[m] > 0:
			result.stat1.monthlyave[m] /= result.stat1.monthlycount[m]
		else:	
			result.stat1.monthlyave[m] = None
		if result.stat2.monthlycount[m] > 0:
			result.stat2.monthlyave[m] /= result.stat2.monthlycount[m]
		else:	
			result.stat2.monthlyave[m] = None
	result.pbias_stat = (result.stat2.totave - result.stat1.totave) / (result.stat1.totave) if abs(result.stat1.totave) > 0.0 else 0.0
	monlist = set()
	for m in range(1,13):
		if result.stat1.monthlyave[m] != None and result.stat2.monthlyave[m] != None:
			monlist.add(m)
	if len(monlist)	>0:	
		result.monr2 = numpy.corrcoef([result.stat1.monthlyave[m] for m in sorted(monlist)],
                                   [result.stat2.monthlyave[m] for m in sorted(monlist)])[0][1] ** 2
	else:
		result.monr2 = 0.0 																																		
			
## atbilstosi definicijai ir otradi!	
##		result.pbias = (result.stat1.average - result.stat2.average) / (result.stat1.average) if abs(result.stat1.average) > 0.0 else 0.0
##	print result
	return result		
		
	
	
	
Tcalvalperiod = namedtuple('Tcalval','calibrationperiod validationperiod datacount calibrationcount')
class Ttimeseriesstat:
	def __init__(self, acount = 0, aaverage = 0.0, astdev = 0.0):
		self.count = acount ## matching count
		self.average = aaverage ## matching ave
		self.stdev = astdev ## matching stdev
		self.totave = 0.0 ## statistical ave
		self.totcount = 0 ## total count in period
		self.monthlyave = dict((i,0.0) for i in range(1,13)) ## statistical monthlyave
		self.monthlycount = dict((i,0) for i in range(1,13))## statistical ave
	def __str__(self):
		return "N={0.count} Ave={0.average} STDEV={0.stdev}".format(self)
class Tmutualstat:
	def __init__(self):
		self.stat1 = Ttimeseriesstat()
		self.stat2 = Ttimeseriesstat()
		self.corrcoef = 0.0
		self.r2 = 0.0
		self.nse = 0.0 ## nse for matching obs/mod data points
		self.pbias = 0.0 ## pbias for matching obs/mod data points	
		self.pbias_stat = 0.0 ## pbias for all obs/mod data points (in the same periods)
		self.monr2 = 0.0 ## correlation coef squared obs/mod of monthlyave (12 points)
	def __str__(self):
		return "S1:"+self.stat1.__str__()+"\n"+"S2:"+self.stat2.__str__()+"\n"+"R={0.corrcoef} R2={0.r2} NSE={0.nse} PBIAS={0.pbias}".format(self)


#obs = observations.TObservationData()
#obs.ReadFromFile(settings.Q_DATA)
#calibration.print_statistics(obs, yearthreshold = 180)	
#del obs
#obs = observations.TObservationData()
#obs.ReadFromFile(settings.WQ_DATA)
#calibration.print_statistics(obs, yearthreshold = 4)	
#del obs
stat_fields = (
              ("SUBSTANCE","TEXT"), ("CATCHMENTID","LONG"), ("STATIONID","LONG"), ("IS_RESERVOIR","LONG"), ("DATACOUNT","LONG"), 
              ("CALIB_PER","TEXT"), ("CALIB_COUNT","LONG"), ("CALIB_OBSAVE","DOUBLE"), ("CALIB_CALCAVE","DOUBLE"), ("CALIB_NSE","DOUBLE"), ("CALIB_PBIAS","DOUBLE"), ("CALIB_R2","DOUBLE"),("CALIB_MONR2","DOUBLE"),("CALIB_MON_PBIAS","DOUBLE"),
              ("VALID_PER","TEXT"), ("VALID_COUNT","LONG"), ("VALID_OBSAVE","DOUBLE"), ("VALID_CALCAVE","DOUBLE"), ("VALID_NSE","DOUBLE"), ("VALID_PBIAS","DOUBLE"), ("VALID_R2","DOUBLE"),("VALID_MONR2","DOUBLE"),("VALID_MON_PBIAS","DOUBLE")
			  )					
def get_sta_subst_stat(station, subst,
					   calvalobj, obsdata,
					   rchdata, rsvdata, 
					   subbasinnr, reservoirnr, catchment,
						multiplier = 1.0):
	"""
	calculates statistical parameter set for observation station sta and substance subst
	calvalobj - calibration/validation time periods object returned by function calibration.create_calval_info 
	obsdata - TTable object containing Date column and (subst, staid) columns for observation data returned by observations.TObservationData.export_data
	rchdata, rsvdata - pandas table object containing calculated time series for reach/reservoir, this is prepared by calibration.read_output_daily
	subbasinnr, reservoirnr - local numbers of subbasin/reservoir in watershed
	catchment - catchment object
	multiplier - multiplier by which to multiply calculation result time series before comparison
	"""
	sta_subst_data = {}
	staid = station.id
	calval = calvalobj.get(staid)
	if calval != None:
		obssubst = model_obs_map.get(subst) ## find correspondance between  modeled substance name and name in observation file
		#print subst, "::::", obssubst
		if obssubst != None	and obsdata.getCol((staid, obssubst)) != None:
			calvalsubstname = obssubst if obssubst[0:2] !="Q-" else obssubst[2:] ## calval object has names for concentrations not for loads!
			#print subst, "::::", obssubst, '---', calvalsubstname
			calvalsubst = calval.get(calvalsubstname)			
			if calvalsubst != None:
				sta_subst_data["CATCHMENTID"] = catchment.id
				sta_subst_data["DATACOUNT"] = calvalsubst.datacount
				#sta_subst_data["DATACALIB"] = calvalsubst.calibrationcount
				sta_subst_data["CALIB_PER"] = ",".join([a[0].strftime("%Y-%m-%d")+"-"+a[1].strftime("%Y-%m-%d") for a in calvalsubst.calibrationperiod])
				sta_subst_data["VALID_PER"] = ",".join([a[0].strftime("%Y-%m-%d")+"-"+a[1].strftime("%Y-%m-%d") for a in calvalsubst.validationperiod])		
				obsdates = obsdata.getCol("Date").Data
				obsq = obsdata.getCol((staid, obssubst)).Data
				if reservoirnr is  None or reservoirnr  <= 0:
					if subbasinnr > 0:						
						calcdates = rchdata.index
						calcq = rchdata[(subbasinnr, subst)]*multiplier
						sta_subst_data["IS_RESERVOIR"] = False
					else:
						return sta_subst_data
				else:
						calcdates = rsvdata.index
						calcq = rsvdata[(reservoirnr, subst)]*multiplier
						sta_subst_data["IS_RESERVOIR"] = True
				print(subst)
				if len(calvalsubst[0]) > 0:
					cal_stat = get_obs_calc_comparison(obsdates, obsq, calcdates, calcq, calvalsubst.calibrationperiod)									
					sta_subst_data["CALIB_COUNT"] = cal_stat.stat1.count
					sta_subst_data["CALIB_OBSAVE"] = cal_stat.stat1.average
					sta_subst_data["CALIB_CALCAVE"] = cal_stat.stat2.average
					sta_subst_data["CALIB_NSE"] = cal_stat.nse
					sta_subst_data["CALIB_PBIAS"] = cal_stat.pbias
					sta_subst_data["CALIB_R2"] = cal_stat.r2
					sta_subst_data["CALIB_MONR2"] = cal_stat.monr2
					sta_subst_data["CALIB_MON_PBIAS"] = cal_stat.pbias_stat
					sta_subst_data["CALIB_MON_OBSAVE"] = cal_stat.stat1.monthlyave
					sta_subst_data["CALIB_MON_CALCAVE"] = cal_stat.stat2.monthlyave
					sta_subst_data["CALIB_MON_OBSCOUNT"] = cal_stat.stat1.totcount
					sta_subst_data["CALIB_MON_CALCCOUNT"] = cal_stat.stat2.totcount
				if len(calvalsubst[1])>0:
					val_stat = get_obs_calc_comparison(obsdates, obsq, calcdates, calcq, calvalsubst.validationperiod)
					sta_subst_data["VALID_COUNT"] = val_stat.stat1.count
					sta_subst_data["VALID_OBSAVE"] = val_stat.stat1.average
					sta_subst_data["VALID_CALCAVE"] = val_stat.stat2.average
					sta_subst_data["VALID_NSE"] = val_stat.nse
					sta_subst_data["VALID_PBIAS"] = val_stat.pbias
					sta_subst_data["VALID_R2"] = val_stat.r2
					sta_subst_data["VALID_MONR2"] = val_stat.monr2
					sta_subst_data["VALID_MON_PBIAS"] = val_stat.pbias_stat
					sta_subst_data["VALID_MON_OBSAVE"] = val_stat.stat1.monthlyave
					sta_subst_data["VALID_MON_CALCAVE"] = val_stat.stat2.monthlyave
					sta_subst_data["VALID_MON_OBSCOUNT"] = val_stat.stat1.totcount
					sta_subst_data["VALID_MON_CALCCOUNT"] = val_stat.stat2.totcount
	print("----------------------------------------------------")		
	print("STATION:",staid, station.name)
	print("SUBSTANCE:", subst)
	print("Reach global ID:", catchment.id, "SUBBASIN nr:", subbasinnr)
	if reservoirnr is not None and reservoirnr  > 0 :
		print("Calculated data from reservoir:", reservoirnr)
	else:	
		print("Calculated data from reach:", subbasinnr)
		#print "Calibration: N={0.stat1.count} AveObs={0.stat1.average} AveCalc={0.stat2.average} NSE={0.nse} PBIAS={0.pbias} r2={0.r2}".format(cal_stat)
		#print "Validation: N={0.stat1.count} AveObs={0.stat1.average} AveCalc={0.stat2.average} NSE={0.nse} PBIAS={0.pbias} r2={0.r2}".format(val_stat)
	print("\t".join(["{0}={1}\n".format(k,sta_subst_data[k]) for k in sorted(sta_subst_data)]))
	print("----------------------------------------------------")		
	return sta_subst_data
	

def prepare_calibration_overview(project,  watershednamelist = [], txtFileName = "",  calibration_fraction = 2.0/3.0, allow_normalize_by_area = True):
	print("Reading Q observations")
	qobs = observations.TObservationData()
	qobs.ReadFromFile(settings.Q_DATA)
	calval_q = create_calval_info(qobs, yearthreshold=180, calibrationthreshold=5*365, 
	             startyear=settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NYSKIP"],
	             endyear=settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NBYR"]-1,
	             calibration_fraction=calibration_fraction, fullyears=False)
	#for staid, data in calval_q.items():
	#	print (staid, qobs.stations[staid].name, data)

	## override automatic cal/val periods from settings.calval_periods_wq variable	
	try:
		for staid, vdef in settings.calval_periods_q.items():
			print("Overriding automatic calibration/validation periods for station:", staid)
			cal = vdef.get('cal')
			val = vdef.get('val')
			sta = calval_q.get(staid)
			if sta!=None:
				for subst, calvalper in sta.items():
					cp = calvalper.calibrationperiod
					if cal != None:
						cp = []
						for per in cal:
							cp.append((datetime.datetime(*per[0]), datetime.datetime(*per[1])))
					vp = calvalper.validationperiod
					if val != None:
						vp = []
						for per in val:
							vp.append((datetime.datetime(*per[0]), datetime.datetime(*per[1])))
					dc = calvalper.datacount
					cc = calvalper.calibrationcount
					calval_q[staid][subst] = Tcalvalperiod(cp, vp, dc, cc)
	except:
		print("WARNING: settings.calval_periods_q not defined")
		pass

	#print_statistics(qobs, yearthreshold = 180)

	print("Reading WQ observations")
	wqobs = observations.TObservationData()
	wqobs.ReadFromFile(settings.WQ_DATA)
	calval_wq = create_calval_info(wqobs, yearthreshold=4, calibrationthreshold=5*12, 
				 startyear=settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NYSKIP"],
				 endyear=settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NBYR"]-1,
				 calibration_fraction=calibration_fraction, fullyears=True)
## override automatic cal/val periods from settings.calval_periods_wq variable
	try:
		for staid, vdef in settings.calval_periods_wq.items():
			print("Overriding automatic calibration/validation periods for station:", staid)
			cal = vdef.get('cal')
			val = vdef.get('val')
			sta = calval_wq.get(staid)
			if sta!=None:
				for subst, calvalper in sta.items():
					cp = calvalper.calibrationperiod
					if cal != None:
						cp = []
						for per in cal:
							cp.append((datetime.datetime(*per[0]), datetime.datetime(*per[1])))
					vp = calvalper.validationperiod
					if val != None:
						vp = []
						for per in val:
							vp.append((datetime.datetime(*per[0]), datetime.datetime(*per[1])))
					dc = calvalper.datacount
					cc = calvalper.calibrationcount
					calval_wq[staid][subst] = Tcalvalperiod(cp, vp, dc, cc)						
	except:
		print("WARNING: settings.calval_periods_wq not defined")
		pass
	#print_statistics(wqobs, yearthreshold = 4)
	#for staid, data in calval_wq.iteritems():
	#	print staid, wqobs.stations[staid].name, data
#	cp = [(datetime.datetime(1998,1,1,0,0), datetime.datetime(2002,12,31,0,0))]	
#	vp = [(datetime.datetime(1997,1,1,0,0), datetime.datetime(1997,12,31,0,0)),(datetime.datetime(2003,1,1,0,0), datetime.datetime(2004,12,31,0,0))]
#	dc = calval_wq[31][model_obs_map["NO3"]].datacount
#	cc = calval_wq[31][model_obs_map["NO3"]].calibrationcount
#	calval_wq[31][model_obs_map["NO3"]] = Tcalvalperiod(cp, vp, dc, cc)
#	calval_wq[31][model_obs_map["NTOT"]] = Tcalvalperiod(cp, vp, dc, cc)
#	calval_wq[31][model_obs_map["PO4"]] = Tcalvalperiod(cp, vp, dc, cc)
#	calval_wq[31][model_obs_map["PTOT"]] = Tcalvalperiod(cp, vp, dc, cc)
	
	
	castalist_q = read_catchment_station_featureclass(settings.Q_STATIONS_CATCHMENTS)
	castalist_wq = read_catchment_station_featureclass(settings.WQ_STATIONS_CATCHMENTS)
	
	startdate = datetime.datetime(settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NYSKIP"], 1, 1)
	enddate = datetime.datetime(settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NBYR"]-1, 12, 31)
	
	qdata = qobs.export_table(startdate=startdate, enddate=enddate)
	wqdata = wqobs.export_table(startdate=startdate, enddate=enddate)
	AddObsWQLoadColumns(wqdata)

	all_stat = {}
	for wID, wshed in project.watersheds.items():
		##print watershednamelist, wshed.ProjectName(), wshed.ProjectName() in watershednamelist
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("                     WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			q_stlist = watershed_station_list(wshed, castalist_q)
			wq_stlist = watershed_station_list(wshed, castalist_wq)
			if len(q_stlist)>0 or len(wq_stlist)>0:
				## make list of reservoir numbers of catchments in rsvmap			 (None if catchment does not have reservoir)
				resid=1
				# reservoir local numbers
				resmap={}
				for cment in wshed.catchments:
					# if cment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir: continue
					# if not cment.hasReservoir(): continue
					if not sqliteSetup.CatchmentSetup.hasSWATReserv(cment): continue
					resmap[cment.localsubbasinnr]=resid
					resid=resid+1

				print("Reading channel_sd_day.txt")
				rchdata = read_output.read_output(settings.setupsDir + wshed.ProjectName() + "/"
											+settings.defaultCaseSubDir + "/" + "channel_sd_day.txt",
															model_reach_pars)
				if len(resmap) > 0: ## read reservoir output only if we have at least one reservoir
					print("Reading reservoir_day.txt")
					rsvdata = read_output.read_output(settings.setupsDir + wshed.ProjectName() + "/"
															+settings.defaultCaseSubDir + "/" + "reservoir_day.txt",
															model_res_pars)
				else:
					rsvdata = None
				# check daily discharge	
				if len(q_stlist)>0:
					for sta in q_stlist:
						staid = sta[0] ## station id
						subbasinnr = sta[1] ## localsubbasinnr	
						
						if staid in qobs.stations:
							subst = "Q"
							mult = sta[2] if allow_normalize_by_area else 1.0 ## area multiplier
							if mult != 1.0:
								print("Area multiplier {0} applied".format(mult))
							rsvnr = resmap.get(subbasinnr, None)
							if sta[3] == 0: #  use results from reach instead of reservoir
								rsvnr = None
							all_stat[(staid, subst)] = get_sta_subst_stat(qobs.stations[staid], subst, calval_q, qdata, rchdata, rsvdata, subbasinnr, rsvnr, wshed.catchments[subbasinnr-1], multiplier = mult)
				# check WQ substances
				if len(wq_stlist)>0:					
					for sta in wq_stlist:
						staid = sta[0] ## station id
						subbasinnr = sta[1] ## localsubbasinnr	
						if staid in wqobs.stations:
							for subst in model_output_substances:
								if subst != "Q":
									mult = sta[2] if allow_normalize_by_area and subst[0] == "Q" else 1.0 ## area multiplier
									if mult != 1.0:
										print("Area multiplier {0} applied".format(mult))
									rsvnr = resmap.get(subbasinnr, None)
									if sta[3] == 0: #  use results from reach instead of reservoir
										rsvnr = None
									all_stat[(staid, subst)] = get_sta_subst_stat(wqobs.stations[staid], subst, calval_wq, wqdata, rchdata, rsvdata, subbasinnr, rsvnr, wshed.catchments[subbasinnr-1], multiplier = mult)
	
	if txtFileName != "":
		print("Preparing results in:" + txtFileName)
		dirwsp=os.path.split(txtFileName)[0]
		if not os.path.exists(dirwsp):
			os.makedirs(dirwsp)
		with open(txtFileName,"w",encoding="utf-8") as ftxt:
			header = ["STAID","STANAME","SUBSTANCE","CATCHMENTID","IS_RESERVOIR","DATACOUNT",
					"CALIB_PER","CALIB_COUNT","CALIB_NSE","CALIB_PBIAS",
					"VALID_PER","VALID_COUNT","VALID_NSE","VALID_PBIAS",
					"CALIB_MON_PBIAS", "CALIB_MONR2",
					"VALID_MON_PBIAS", "VALID_MONR2",]
			ftxt.write("\t".join(header)+"\n");
			for k in sorted(all_stat.keys()):
				v = all_stat[k]
				(staid, subst) = k
				staname = qobs.stations[staid].name if subst == "Q" else wqobs.stations[staid].name
				lineitems = [str(staid), staname, subst]
				for h in header[3:]:
					val = v.get(h)
					sval = str(val) if val !=None else ""
					lineitems.append(sval)
				ftxt.write("\t".join(lineitems)+"\n");
	return all_stat
