import sys

import os, sys, shutil, datetime, time
import copy
from enum import Enum, unique
from typing import Set, Any, List, Dict, Iterable, Optional, Tuple
#import arcpy
import numpy as np
import pandas as pd
from playhouse.shortcuts import model_to_dict, dict_to_model
import config
import settings
from settings import TCatchmentType_table

import PG_helper
import catchments
import drainage,atmosphericdeposition,bufferstrips,transboundary,management,lakesReservoirs
import precipCorrection,wetlands
import updateCST,regionalization,pointsources,riverdata,lup
import waterusage
#import config_utilities
import weatherdata
sys.path.append(settings.swatplus_editor_source+"\\api\\")
from actions.setup_project import SetupProject
from actions.write_files import WriteFiles
from database.project.setup import SetupProjectDatabase
from database.datasets.setup import SetupDatasetsDatabase
#from actions.create_databases import CreateDatasetsDb
from database.project.config import Project_config
from database.project.basin import Parameters_bsn, Codes_bsn

#from database.datasets import basin as ds
#from database.project import base as project_base
#from actions.update_project import UpdateProject
from database.project.simulation import Time_sim, Object_prt,Print_prt,Print_prt_object
from database.project.init import Om_water_ini

from database.datasets import init as ds_init, lum as ds_lum, base as ds_base, hru_parm_db as ds_hru_parm_db
from database.project import base as project_base, gis, routing_unit, channel, connect, aquifer, hydrology, hru, \
		reservoir, soils, init, lum, hru_parm_db, exco, regions, recall, decision_table, climate, structural, ops
from database import lib as db_lib
from fileio.decision_table import D_table_dtl

import bisect
import SWATdefs


def isnull(x):
	return x is None or x == '' or pd.isnull(x)


def get_name(name, id, digits):
	return "{name}{num}".format(name=name, num=str(id).zfill(len(str(digits))))

def get_slope_len( slope):
	# if slope < 1:
	# 	return 121
	# elif slope < 3:
	# 	return 90
	# elif slope < 5:
	# 	return 60
	# elif slope < 8:
	# 	return 30
	# else:
	# 	return 10

	return SWATdefs.SLSUBBSN_ranges[max(bisect.bisect_left(SWATdefs.SLSUBBSN_ranges,(slope,))-1,0)][2]


def get_soil_lte(soil):
	name = 'sand'
	if 86 <= soil.sand <= 100 and 0 <= soil.silt <= 14 and 0 <= soil.clay <= 10:
		name = 'sand'
	elif 70 <= soil.sand <= 86 and 0 <= soil.silt <= 30 and 0 <= soil.clay <= 15:
		name = 'loamy_sand'
	elif 50 <= soil.sand <= 70 and 0 <= soil.silt <= 50 and 0 <= soil.clay <= 20:
		name = 'sandy_loam'
	elif 23 <= soil.sand <= 52 and 28 <= soil.silt <= 50 and 7 <= soil.clay <= 27:
		name = 'loam'
	elif 20 <= soil.sand <= 50 and 74 <= soil.silt <= 88 and 0 <= soil.clay <= 27:
		name = 'silt_loam'
	elif 0 <= soil.sand <= 20 and 88 <= soil.silt <= 100 and 0 <= soil.clay <= 12:
		name = 'silt'
	elif 20 <= soil.sand <= 45 and 15 <= soil.silt <= 52 and 27 <= soil.clay <= 40:
		name = 'clay_loam'
	elif 45 <= soil.sand <= 80 and 0 <= soil.silt <= 28 and 20 <= soil.clay <= 35:
		name = 'sandy_clay_loam'
	elif 0 <= soil.sand <= 20 and 40 <= soil.silt <= 73 and 27 <= soil.clay <= 40:
		name = 'silty_clay_loam'
	elif 45 <= soil.sand <= 65 and 0 <= soil.silt <= 20 and 35 <= soil.clay <= 55:
		name = 'sandy_clay'
	elif 0 <= soil.sand <= 20 and 40 <= soil.silt <= 60 and 40 <= soil.clay <= 60:
		name = 'silty_clay'
	elif 0 <= soil.sand <= 45 and 0 <= soil.silt <= 40 and 40 <= soil.clay <= 100:
		name = 'loamy_sand'
	return soils.Soils_lte_sol.get_or_none(soils.Soils_lte_sol.name == name)

class Swat_spatial_obj(Enum):
	hru="hru"		# HYDROLOGIC RESPONSE UNIT
	hlt="hlt"		# HRU LITE
	ru="ru"			# ROUTING UNIT
	mfl="mfl"		# MODFLOW
	aqu="aqu"		# AQUIFER
	cha="cha"		# CHANNEL
	res="res"		# RESERVOIR
	rec="rec"		# RECALL
	exc="exc"		# EXPORT COEFFICIENTS
	dr="dr"			# DELIVERY RATIO
	can="can"		# CANAL
	pum="pum"		# PUMP
	out="out"		# OUTLET
	sdc="sdc"		# SWAT DEG CHANNEL
	wet="wet"		# HRU TYPE wetland! not SWAT spatioal obj
	
class CatchmentSetup:
	aquifer_id=None
	lsu_id=None
	reserv_id=None
	pond_id=None
	channel_id=None
	rtu_id=None
	@classmethod
	def hasSWATChannel(cls, catchment:catchments.TCatchment):
		return not (catchment.catchment_type is TCatchmentType_table.hasReservoirOnly and CatchmentSetup.hasSWATReserv(catchment))

	@classmethod
	def hasSWATReserv(cls, catchment:catchments.TCatchment):
		if catchment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir:
			return False
		else:
			return catchment.hasReservoir()

	@classmethod
	def getWatersheadOutflow(cls, catchment:catchments.TCatchment):
		if CatchmentSetup.hasSWATReserv(catchment):
			return (Swat_spatial_obj.res,None,catchment)
		elif CatchmentSetup.hasSWATChannel(catchment):
			return (Swat_spatial_obj.sdc,None,catchment)
		else:
			return None

	@classmethod
	def getOutflow(cls, catchment:catchments.TCatchment):
		if catchment.swat.reserv_id is not None:
			return (Swat_spatial_obj.res,catchment.swat.reserv_id,catchment)
		elif catchment.swat.channel_id is not None:
			return (Swat_spatial_obj.sdc,catchment.swat.channel_id,catchment)
		else:
			return None

	# channel aqu flowto.channel flowto.aqu
	@classmethod
	def getConnection(cls, catchment:catchments.TCatchment,fromType:Swat_spatial_obj):
		chain = [	(Swat_spatial_obj.ru,catchment.swat.rtu_id,catchment),
					(Swat_spatial_obj.sdc,catchment.swat.channel_id,catchment),
					(Swat_spatial_obj.res,catchment.swat.reserv_id,catchment)]
		if catchment.segment.segmentTo is not None:
			flowTo = catchment.segment.segmentTo.catchment
			if flowTo.watershed==catchment.watershed:
				chain.append((Swat_spatial_obj.sdc,flowTo.swat.channel_id,flowTo))
				chain.append((Swat_spatial_obj.res,flowTo.swat.reserv_id,flowTo))
				#chain.append((Swat_spatial_obj.out,flowTo.swat.channel_id,flowTo))
			#else:
			#	#chain.append((Swat_spatial_obj.sdc,None,flowTo))
			#	#chain.append((Swat_spatial_obj.res,None,flowTo))
			#	#chain.append((Swat_spatial_obj.out,flowTo.swat.channel_id,flowTo))
		#else:
		#	#chain.append((Swat_spatial_obj.sdc,None,None))
		#	#chain.append((Swat_spatial_obj.res,None,None))
		#	#chain.append((Swat_spatial_obj.out,None,None))
		def getChainElem(startFrom=0):
			for i in range(startFrom,len(chain)):
				if chain[i][1] is not None:
					return chain[i]
			return None
		res = None
		if fromType==Swat_spatial_obj.hru:
			res = getChainElem(0)
		elif fromType==Swat_spatial_obj.wet:
			res = getChainElem(1)
		elif fromType==Swat_spatial_obj.ru:
			res = getChainElem(1)
		elif fromType==Swat_spatial_obj.aqu:
			res = getChainElem(1)
		elif fromType==Swat_spatial_obj.sdc:
			res = getChainElem(2)
		elif fromType==Swat_spatial_obj.res:
			res = getChainElem(3)
		else:
			res = None
		return res
#-----------------------------------------------------------------------------
# case of catchment_type
# 	hasChannelOnly=1:
#		channel => channel
#		lakes => wetlands
#	hasChannelAndReservoir=2:
#		channel => channel
#		lakes => wetlands
#		res => res
#	hasReservoirOnly=3:
#		lakes+res => res
#	hasNoChannelAndReservoir = 4:
#			 => channel
#		lakes => wetlands
#-----------------------------------------------------------------------------
# if has no HRUs:
# 	aquifer_id=lsu_id=rtu_id=None
#-----------------------------------------------------------------------------
#     connections
# HRU ==> RTU,aquifer
# RTU ==> [aquifer,channel[reservoir[flowTo.channel[flowTo.reservoir]]]]
# aquifer ==> [channel[reservoir[flowTo.channel[flowTo.reservoir]]]]
# channel ==> [reservoir[flowTo.channel[flowTo.reservoir]]]
# reservoir ==> [flowTo.channel[flowTo.reservoir]]
#-----------------------------------------------------------------------------

class SqliteSetup:
	"""
	class representing one SWATPlus setup in sqlite format
	"""
	#ChangeCoefficient=coefficients.ChangeCoefficient ## assign method for changing of coefficients
	#updateDrainage=drainage.updateDrainage ## assign method for updating drainage parameters
	#updateAtmosphericDeposition=atmosphericdeposition.updateAtmosphericDeposition ## assign method for updating atmdep
	#updateBufferStrips = bufferstrips.updateBufferStrips ## assign method for updating buffer strip width
	#updateFilterStripsOP = bufferstrips.updateFilterStripsOP
	#updateTransboundaryInlets=transboundary.updateTransboundaryInlets ## update transboundary inlets
	#updateReservoirs=lakesReservoirs.updateReservoirs ## function for updating res table
	#updateLakes=lakesReservoirs.updateLakes ## function for updating pnd table
	#updatePrecipCorrection=precipCorrection.updatePrecipCorrection
	#updateManagement=management.updateManagement ## updating management operations in mdb file
	#updateGW_NPConcentration=gw.updateGW_NPConcentration
	#updateWetlands=wetlands.updateWetlands
	#updateRegionalCoefficients=regionalization.updateRegionalCoefficients
	#FillCST=updateCST.FillCST
	#updateMonthlyPointSources=pointsources.updateMonthlyPointSources
	#updateLup=lup.updateLup
	#updateWUS = waterusage.updateWUS
	#updateCoefficientsByCatchment = regionalization.updateCoefficientsByCatchment

	def __init__(self,awatershed):
		self.globalsetupspath = settings.setupsDir ## very important to do it here in case settings variables are overriden
		self.watershed = awatershed
		self.watershed.sqliteSetup = self
		self.watershed.external_inlets_recall = {} # Dict[int, int] external_inlets_recall[catchment id]= recalID
		self.deep_aquifers_id = None
		self.lastsubdir=""
		self.project_db = project_base.db
		self.CreateSetupPath()
		self.EditorVersion = "2.0.4"
		with open(settings.swatplus_editor_source+"\\"+"appsettings.json","r") as appsettingsjson:
			import json
			self.EditorVersion = json.load(appsettingsjson)["version"]

		self.CreateDBFile()
		# append decision_table
		#from fileio.decision_table import D_table_dtl
		#D_table_dtl(r"s:\Calculations\SWAT\SWAT_PLUS_SVN\swat_lt\Projects\Setup_2020_coarse\res_rel.dtl").read("datasets")


		for c in self.watershed.catchments:
			c.swat = CatchmentSetup()

	def __del__(self):
		pass

	## helper methods for filepath and filename
	def SetupPath(self):
		return self.globalsetupspath+self.watershed.ProjectName()+"/"
	def dbFileName(self):
		return self.watershed.watershedName+".sqlite"
	def dbFilePath(self):
		#return self.SetupPath(), self.dbFileName()
		return os.path.join(self.SetupPath(), settings.defaultCaseSubDir, self.dbFileName())

	#def wshedFeatureClass(self):
	#	return self.dbFilePath()+"/"+wshedFCname
	#def rchFeatureClass(self):
	#	return self.mdbFilePath()+"/"+reachFCname
	#def mpFeatureClass(self):
	#	return self.mdbFilePath()+"/"+mpFCname
	#def fullhruFeatureClass(self):
	#	return self.mdbFilePath()+"/"+fhruFCname

	def CreateSetupPath(self):
		casesubdir = os.path.join(self.SetupPath(), settings.defaultCaseSubDir)
		if not os.path.exists(casesubdir):
			print("Creating directory of watershed:"+casesubdir)
			os.makedirs(casesubdir)

	def InitSetupDB(self):
		SetupProjectDatabase.init(self.dbFilePath())

	def CreateDBFile(self):
		"""
		method creates new db file for a setup
		"""
		self.CreateSetupPath()
		projName, projExt = os.path.splitext(self.dbFileName())
		#from pathlib import Path; refDBPath=str(Path(swat_db).relative_to(projdir))
		#refDBPath=os.path.relpath(settings.swatplus_datasets,self.SetupPath())
		db_file = self.dbFilePath()
		#with open(db_file, "w") as f:f.write("")
		if os.path.exists(db_file):
			os.remove(db_file)
		settingsFile = self.SetupPath()+"\\"+projName+".json"
		SetupProject(db_file, "2.0.0", projName, settings.swatplus_datasets, True, False)

	def SetSimulationPeriod(self):
		"""
		set simulation period
		"""
		year_start,day_start =settings.SimulationPeriod["IYR"],settings.SimulationPeriod["IDAF"]
		year_end,day_end = year_start+settings.SimulationPeriod["NBYR"]-1,settings.SimulationPeriod["IDAL"]
		Time_sim.update_and_exec(day_start, year_start, day_end, year_end, 0)
		Time_sim.select()
		# should not use NYSKIP here, otherwise connections between watersheds will not work, - output file shoudl contain whole period
		#Print_prt.update(nyskip = settings.SimulationPeriod["NYSKIP"]).execute()
		Print_prt.update(nyskip=0).execute()
		Print_prt_object.update(daily=False, monthly=False, yearly=False, avann=False).execute()
		for period, outputs in settings.Output.items():
			for o in outputs:
				data={period: True}
				Print_prt_object.update(**data).where(Print_prt_object.name==o).execute()
		
		#Print_prt.update(soilout=1).execute() # debug

		print("Simulation period:", settings.SimulationPeriod)


	def write_atmodep(self, setupDir):
		atmocli = climate.Atmo_cli.select().first()
		dest_file = setupDir + '\\' + f"{atmocli.filename}" #TODO - file name from db
		print('Writing atmospheric deposition file:', dest_file)
		# annual data supported only

		with open(dest_file, 'w') as f:
			f.write(f"{atmocli.filename}: atmospheric deposition file -  written by PAICSWAT+ script {datetime.datetime.now()}\n")
			f.write('NUM_STA TIMESTEP MO_INIT YR_INIT NUM_AA\n')
			# must sort atmospheric deposition stations by name, otherwise SWAT+ could find wrong station or do not find at all
			stations = [atmosta for atmosta in climate.Atmo_cli_sta.select().where(
				climate.Atmo_cli_sta.atmo_cli==atmocli).order_by(climate.Atmo_cli_sta.name)]
			#stations = sorted(stations, key=lambda x: x.name)
			timestep='aa'
			f.write(f'{len(stations)} {timestep} 0 0 0\n')
			for atmosta in stations:
				atmdata = climate.Atmo_cli_sta_value.select().where(
					climate.Atmo_cli_sta_value.sta == atmosta).first()
				f.write(f'{atmosta.name}\n{atmdata.nh4_wet}\n{atmdata.no3_wet}\n{atmdata.nh4_dry}\n{atmdata.no3_dry}\n')

	def FillWeatherTables(self):
		"""
		method fills weather data related tables subPcp, etc.
		"""
		print("Preparing weather tables")
		# Find unique combinations of observation stations per parameter and wgn station

		weatherstations = []
		for cment in self.watershed.catchments:
			if len(cment.HRUs)>0:
				c = {k: c.id for k, c in cment.weatherstations.items()}
				c['wgn'] = cment.wgnstation['id'] #wgnstation is dict()
				c['catchmentid'] = cment.id
				weatherstations.append(c)
		weatherstations = pd.DataFrame(weatherstations)
		if len(weatherstations)>0:
			# weather generator tables
			wgn_stations=weatherstations['wgn'].unique()
			wgn_sta_df = self.watershed.project.wgndata['stations']
			wgn_data_df = self.watershed.project.wgndata['data']
			wgns=[]
			wgn_data_fields=['month', 'tmp_max_ave', 'tmp_min_ave', 'tmp_max_sd', 'tmp_min_sd', 'pcp_ave', 'pcp_sd', 'pcp_skew',
			 'wet_dry', 'wet_wet', 'pcp_days', 'pcp_hhr', 'slr_ave', 'dew_ave', 'wnd_ave']
			wgn_sta_fields=['id', 'name', 'lon', 'lat', 'elev', 'rain_yrs']
			for wgn_id in wgn_stations:
				wgn_sta=wgn_sta_df[wgn_sta_df['id']==wgn_id].iloc[0]
				climate.Weather_wgn_cli.create(**{f:wgn_sta[f] for f in wgn_sta_fields})

				wgnd=[]
				for r in wgn_data_df[wgn_data_df['wgn_id']==wgn_id].itertuples(index=False):
					r= r._asdict()
					d={f:r[f] for f in wgn_data_fields}
					d['weather_wgn_cli']=wgn_id
					wgnd.append(d)
				db_lib.bulk_insert(self.project_db, climate.Weather_wgn_cli_mon, wgnd)
		# activate atmoshperic deposition
		atmocli = climate.Atmo_cli.create(filename='atmodep.cli', timestep='aa',yr_init=0,mo_init=0,num_aa=0)

		# here can implement grouping of weather stations if necessary
		# default 1 weather station per catchment
		wsta_list=[]
		wsta_catchment={}
		precipitation_nums=set()
		for cment in self.watershed.catchments:
			if len(cment.HRUs)>0:
				# atmospheric deposition per catchment
				if cment.atmosphericdeposition is not None:
					# atm = { 'nh4_wet': 0,
					# 		'no3_wet': 0,
					# 		'nh4_dry': cment.localsubbasinnr,
					# 		'no3_dry': cment.localsubbasinnr,
					# }
					atm = { 'nh4_wet': cment.atmosphericdeposition[0],
							'no3_wet': cment.atmosphericdeposition[1],
							'nh4_dry': cment.atmosphericdeposition[2],
							'no3_dry': cment.atmosphericdeposition[3]
					}
				else:
					atm = { 'nh4_wet': 0,
							'no3_wet': 0,
							'nh4_dry': 0,
							'no3_dry': 0}

#visii pcp, slr, etc./ failu un atmodep staciju nosaukumi jabut sortetiem, savadak nepareizi atradis!!!!

				atmoclista=climate.Atmo_cli_sta.create(atmo_cli=atmocli,name=f"atm{cment.id}")
				atm['timestep']=1
				atm['sta']=atmoclista
				climate.Atmo_cli_sta_value.create(**atm)

				# weather station components per catchment
				wsta = weatherstations[weatherstations['catchmentid']==cment.id].iloc[0]
				d={
					"id": cment.id,
					"name": str(cment.id),
					"wgn": wsta['wgn'],
					"atmo_dep": atmoclista.name,
					"lat": cment.centroidLonLat[1],
					"lon": cment.centroidLonLat[0],
				}
				for k,v in weatherdata.weather_types_PAIC.items():
					d[v]=f"{v}{wsta[k]}.{v}"

				# precipitaion mean correction if applicable
				k='Prec'
				precnum = (wsta[k], None, None)
				if cment.annualprecipitation is not None and cment.annualprecipitation>0.0:
					cmentstaid = cment.weatherstations[k].id
					if cmentstaid in self.watershed.project.statprecip:
						statprecip = self.watershed.project.statprecip[cmentstaid]
						if statprecip is not None and statprecip > 0.0:
							reldif = (cment.annualprecipitation / float(statprecip) - 1)
							print('Precip corr:', cment.id, reldif)
							# specific precipitation pcp file for each catchment required
							# naming includes weather station name and catchment id
							v='pcp'
							d[v]=f"{v}{wsta[k]}_{cment.id}.{v}"
							precnum=(wsta[k], cment.id, reldif)
				precipitation_nums.add(precnum)

				wsta_catchment[cment.id]=d
				wsta_list.append(d)

		# go trhough weather stations add to weather_sta.cli
		for wsta in wsta_list:
			climate.Weather_sta_cli.create(**wsta)


		# assign weather stations to objects
		for cment in self.watershed.catchments:
			if len(cment.HRUs)>0:
				wsta = wsta_catchment[cment.id]
				# assign to catchment -> routing unit
				if cment.swat.rtu_id is None or cment.swat.aquifer_id is None:
					raise(f"No Catchment to assign weather station {cment.id}")
				if self.useRoutingUnits:
					x=connect.Rout_unit_con.get(id=cment.swat.rtu_id)
					x.wst = wsta['id']
					x.save()

				# assign to aquifer
				x=connect.Aquifer_con.get(id=cment.swat.aquifer_id)
				x.wst = wsta['id']
				x.save()
				# assign to HRUs

				# hruids = connect.Rout_unit_ele.select(connect.Rout_unit_ele.obj_id).where(
				# 	(connect.Rout_unit_ele.rtu_id == cment.swat.rtu_id) &
				# 	(connect.Rout_unit_ele.obj_typ == 'hru'))
				hruids = [hru.HRUnumWatershed for hru in cment.HRUs]
				q = connect.Hru_con.update(wst_id=wsta['id']).where(connect.Hru_con.id << hruids)
				q.execute()
				# assign to channel if present
				if cment.swat.channel_id is not None:
					x = connect.Chandeg_con.get(id=cment.swat.channel_id)
					x.wst = wsta['id']
					x.save()
				# assign to reservoir if present
				if cment.swat.reserv_id is not None:
					x = connect.Reservoir_con.get(id=cment.swat.reserv_id)
					x.wst = wsta['id']
					x.save()

		# Assign a default weather station to any aquifer not covered by the
		# catchment loop above (e.g. the deep aquifer created in insert_aquifers).
		# Without this, Aquifer_con.wst_id stays NULL → SWAT+ reads wst=0 →
		# NUM_TOT(0) subscript crash in cli_tmeas.f90.
		if wsta_list:
			default_wst_id = wsta_list[0]['id']
			for aqu in connect.Aquifer_con.select():
				if aqu.wst_id is None:
					print(f'  Warning: aquifer "{aqu.name}" had no weather station; assigning default wst_id={default_wst_id}')
					aqu.wst = default_wst_id
					aqu.save()

		setupDir = self.SetupPath() + f"{settings.defaultCaseSubDir}\\"

		# prepare weather text files
		if not os.path.isdir(setupDir):
			os.makedirs(setupDir)
		if len(weatherstations) > 0:
			for k, v in weatherdata.weather_types_PAIC.items():
				if v!='pcp':
					station_ids = weatherstations[k].unique()
					weatherdata.write_weather(self.watershed.project.weatherdata,setupDir,v, station_ids)
				else:
					weatherdata.write_precipitation(self.watershed.project.weatherdata,setupDir,precipitation_nums)
		# SWATpluseditor does not yet support writing of atmodep.cli file, therefore prepare atmospheric deposition file
		self.write_atmodep(setupDir)
	
	@property
	def useRoutingUnits(self):
		return hasattr(settings, 'RoutingUnitData') and hasattr(settings.RoutingUnitData, 'useRoutingUnits') and settings.RoutingUnitData.useRoutingUnits

	def import_geom(self):
		#self.gis_to_rtu_ids = {}
		#self.gis_to_cha_ids = {}
		#self.gis_to_res_ids = {}
		#self.gis_to_hru_ids = {}
		#self.gis_to_aqu_ids = {}
		#self.gis_to_deep_aqu_ids = {}

		print("Importing routing units")
		self.insert_routing_units()

		print("Importing channels ...")
		self.insert_om_water()
		self.insert_channels()

		print("Importing reservoirs...")
		self.insert_reservoirs()

		print("Importing point source...")
		self.insert_recall()

		print("Importing hrus...")
		self.insert_hrus()
		
		print("Importing aquifers...")
		self.insert_aquifers()

		print("Importing connections...")
		self.insert_connections()

		print("Creating default landscape units...")
		self.insert_lsus()

		print("Define inlets (recall)")
		self.updateInlets_recall()
		self.updateTransfer_recall()
		self.updateExternalInlets_recall()

		print("Define watershead output")
		self.updateWatersheadOutput()

		#if climate.Weather_sta_cli.select().count() > 0:
		#	w_api = WeatherImport(self.project_db_file, False, False)
		#	w_api.match_stations(70)

		#config = Project_config.get()
		#config.imported_gis = True
		#config.save()
		config = Project_config.get_or_create_default(editor_version=self.EditorVersion)
		config.imported_gis = True
		config.input_files_dir = self.SetupPath()+f"{settings.defaultCaseSubDir}\\"
		config.save()


	def insert_routing_units(self):
		"""
		Insert routing unit SWAT+ tables 
		"""
		#cnt = np.max([cment.id for cment in self.watershed.catchments])
		rtu_count = len(self.watershed.catchments)
		topo_count= rtu_count + self.watershed.HRUcount
		fields_count = rtu_count + self.watershed.HRUcount +1;
		id = 1
		if routing_unit.Rout_unit_rtu.select().count() == 0:
			topography = []
			fields = []
			rout_units = []
			rout_unit_cons = []
			for cment in self.watershed.catchments:
				if not cment.hasHRUs(): continue
				#id = int(cment.id)
				#id = i
				#self.gis_to_rtu_ids[cment.id] = i
				rtu_name = get_name('rtu', cment.localsubbasinnr, rtu_count)
				lon,lat = cment.centroidLonLat
				area =  (cment.area+cment.externalarea)/10000
				slope = cment.HRUs[0].slope / 100 if len(cment.HRUs)>0 else 1/10000
				slp_len = get_slope_len(slope)
				topo = {
					'id': id,
					'name': get_name('toportu', id, topo_count),
					'slp': slope,
					'slp_len': slp_len,
					'lat_len': slp_len,
					'dist_cha': 121.0,
					'depos': 0,
					'type': 'sub'
				}
				topography.append(topo)

				field = {
					'id': id,
					'name': get_name('fld_ru', id, fields_count),
					'len': 500,
					'wd': 100,
					'ang': 30
				}
				fields.append(field)

				rtu = {
					'id': id,
					'name': rtu_name,
					'topo': id,
					'field': id
				}
				rout_units.append(rtu)

				rtu_con = {
					'rtu': id,
					'id': id,
					'name': rtu_name,
					'gis_id': cment.id,
					'elev': cment.elevation,
					'lat': lat,
					'lon': lon,
					'area': area,
					'ovfl': 0,
					'rule': 0
				}
				rout_unit_cons.append(rtu_con)
				cment.swat.rtu_id = id
				id+=1
			if self.useRoutingUnits:
				db_lib.bulk_insert(self.project_db, hydrology.Topography_hyd, topography)
				db_lib.bulk_insert(self.project_db, hydrology.Field_fld, fields)
				db_lib.bulk_insert(self.project_db, routing_unit.Rout_unit_rtu, rout_units)
				db_lib.bulk_insert(self.project_db, connect.Rout_unit_con, rout_unit_cons)
		
	def insert_om_water(self):
		db_lib.bulk_insert(self.project_db, init.Om_water_ini, init.Om_water_ini.get_default_data())

	def UpdateChannelCoefs(self, table, valuedict):
		for cment in self.watershed.catchments:
			if not CatchmentSetup.hasSWATChannel(cment) or not cment.hasHRUs(): continue
			dfc = cment.coefficients
			if dfc is not None:
				dfc = dfc[dfc['table'] == table]
				for r in dfc.itertuples(index=False):
					r = r._asdict()
					self.UpdateCoefficient(valuedict[cment.localsubbasinnr], r['coefficient'], r['type'], r['value'])

	def GetChannel_Nut(self):
		default_nut={
			'name': 'nutcha1',
			'plt_n': 0,
			'ptl_p': 0,
			'alg_stl': 1,
			'ben_disp': 0.05,
			'ben_nh3n': 0.5,
			'ptln_stl': 0.05,
			'ptlp_stl': 0.05,
			'cst_stl': 2.5,
			'ben_cst': 2.5,
			'cbn_bod_co': 1.71,
			'air_rt': 50,
			'cbn_bod_stl': 0.36,
			'ben_bod': 2,
			'bact_die': 2,
			'cst_decay': 1.71,
			'nh3n_no2n': 0.55,
			'no2n_no3n': 1.1,
			'ptln_nh3n': 0.21,
			'ptlp_solp': 0.35,
			'q2e_lt': 2,
			'q2e_alg': 2,
			'chla_alg': 50,
			'alg_n': 0.08,
			'alg_p': 0.015,
			'alg_o2_prod': 1.6,
			'alg_o2_resp': 2,
			'o2_nh3n': 3.5,
			'o2_no2n': 1.07,
			'alg_grow': 2,
			'alg_resp': 2.5,
			'slr_act': 0.3,
			'lt_co': 0.75,
			'const_n': 0.02,
			'const_p': 0.025,
			'lt_nonalg': 1,
			'alg_shd_l': 0.03,
			'alg_shd_nl': 0.054,
			'nh3_pref': 0.5
		}


		nut_dict={}
		for cment in self.watershed.catchments:
			# if cment.catchment_type is TCatchmentType_table.hasReservoirOnly: continue
			if not CatchmentSetup.hasSWATChannel(cment): continue
			nut=default_nut.copy()

			nut_dict[cment.localsubbasinnr]=nut
		self.UpdateChannelCoefs('nutrients_cha',nut_dict)

		nut_dict= {k: frozenset(x.items()) for k, x in nut_dict.items() }
		grouped_nut_dict = self.group_dict(nut_dict)

		iddict={}
		with self.project_db.atomic():
			for row, ids in grouped_nut_dict.items():
				# check common name
				name=f"nutcha_{ids[0]:05d}"
				row=dict(row)
				row['name']=name
				row['id']=None
				pi = channel.Nutrients_cha.create(**row)
				for iid in ids:
					iddict[iid]=pi.id
		return iddict

	def GetChannel_hydSed(self):
		hyd_dict={}
		for cment in self.watershed.catchments:
			# if cment.catchment_type is TCatchmentType_table.hasReservoirOnly: continue
			if not CatchmentSetup.hasSWATChannel(cment): continue
			chSeg = cment.segment
			#id =int(cment.id)
			#cha_name = get_name('cha', int(chSeg.id), cnt)
			cha_name = get_name('cha', cment.localsubbasinnr , len(self.watershed.catchments))
			# Channel tables
			isNotFictive = not cment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir
			cmentUpsreamTotalArea = cment.totalarea
			hyd_cha = {
				'name': 'hyd%s' % cha_name,
				'order': "1",
				'wd': chSeg.width if isNotFictive else cmentUpsreamTotalArea / (0.5 * 5 * 3.154e+7),
				'dp': chSeg.depth if isNotFictive else 5,
				'slp': chSeg.getSegmentSlopeFromNodes(0.001),  # row.slo2 / 100,
				'len': chSeg.length / 1000 if isNotFictive else 0.001,  # row.len2 / 1000,
				'mann': chSeg.ManningCoef,
				'k': 1,
				'erod_fact': 0.01,
				'cov_fact': 0.005,
				'wd_rto': 4 if chSeg.depth == 0 else chSeg.width / chSeg.depth,
				'eq_slp': 0.001,
				'd50': 12,
				'clay': 50,
				'carbon': 0.04,
				'dry_bd': 1,
				'side_slp': 0.5,
				'bed_load': 0.5,
				't_conc': 10,
				'shear_bnk': 0.75,
				'hc_erod': 0.1,
				'hc_ht': 0.3,
				'hc_len': 0.3
			}

			hyd_dict[cment.localsubbasinnr]=hyd_cha

		self.UpdateChannelCoefs('hyd_sed_lte_cha',hyd_dict)
		# channel.hyd without grouping
		iddict = {}
		with self.project_db.atomic():
			for id, row in hyd_dict.items():
				## NEWERROR NOT NULL constraint failed: hyd_sed_lte_cha.fps,fpn,n_conc,p_conc,p_bio
				row["fps"] = 1
				row["fpn"] = 1
				row["n_conc"] = 1
				row["p_conc"] = 1
				row["p_bio"] = 1
				pi = channel.Hyd_sed_lte_cha.create(**dict(row))
				iddict[id] = pi.id

		return iddict

	def insert_channels(self):
		"""
		Insert channel lte SWAT+ tables from GIS database.
		"""
		#cnt = np.max([int(c.id) for c in self.watershed.catchments])#get_max_id(gis.Gis_channels)
		cnt = len(self.watershed.catchments)
		nut_per_cha = self.GetChannel_Nut()
		hydsed_per_cha = self.GetChannel_hydSed()


		if channel.Channel_lte_cha.select().count() == 0:
			init = channel.Initial_cha.create( name='initcha1', org_min=1)


			hydrology_chas = []
			channel_chas = []
			channel_cons = []
			id=1
			for cment in self.watershed.catchments:
				#if cment.catchment_type is TCatchmentType_table.hasReservoirOnly: continue
				if not CatchmentSetup.hasSWATChannel(cment): continue
				chSeg = cment.segment
				cha_name = get_name('cha', cment.localsubbasinnr , cnt)

				chan_cha = {
					'id': id,
					'name': cha_name,
					'hyd': hydsed_per_cha.get(cment.localsubbasinnr),
					'init': init.id,
					'nut': nut_per_cha.get(cment.localsubbasinnr)
				}
				channel_chas.append(chan_cha)
				chan_con = {
					'lcha': id,
					'id': id,
					'name': cha_name,
					'gis_id': cment.id,
					'lat': cment.centroidLonLat[1],#row.midlat,
					'lon': cment.centroidLonLat[0],#row.midlon,#
					'area': chSeg.length*chSeg.width/10000,#row.areac,
					'ovfl': 0,
					'rule': 0
				}
				channel_cons.append(chan_con)
				cment.swat.channel_id = id
				id+=1
			#db_lib.bulk_insert(self.project_db, channel.Hyd_sed_lte_cha, hydrology_chas)
			db_lib.bulk_insert(self.project_db, channel.Channel_lte_cha, channel_chas)
			db_lib.bulk_insert(self.project_db, connect.Chandeg_con, channel_cons)

	def UpdateReservoirCoefs(self, table, valuedict):
		for cment in self.watershed.catchments:
			if not CatchmentSetup.hasSWATReserv(cment) or not cment.hasHRUs(): continue
			dfc = cment.coefficients
			if dfc is not None:
				dfc = dfc[dfc['table'] == table]
				for r in dfc.itertuples(index=False):
					self.UpdateCoefficient(valuedict[cment.localsubbasinnr], r.coefficient, r.type, r.value)

	def GetReservoir_Nut(self):
		default_nut={
			'mid_start': 5,
			'mid_end': 10,
			'mid_n_stl': 5.5,
			'n_stl': 5.5,
			'mid_p_stl': 10,
			'p_stl': 10,
			'chla_co': 1,
			'secchi_co': 1,
			'theta_n': 1,
			'theta_p': 1,
			'n_min_stl': 0.1,
			'p_min_stl': 0.01
		}


		nut_dict={}
		for cment in self.watershed.catchments:
			if not CatchmentSetup.hasSWATReserv(cment): continue
			nut=default_nut.copy()

			nut_dict[cment.localsubbasinnr]=nut

		self.UpdateReservoirCoefs('nutrients_res',nut_dict)

		nut_dict= {k: frozenset(x.items()) for k, x in nut_dict.items() }
		grouped_nut_dict = self.group_dict(nut_dict)


		iddict={}
		with self.project_db.atomic():
			for row, ids in grouped_nut_dict.items():
				# check common name
				name=f"nutres_{ids[0]:05d}"
				row=dict(row)
				row['name']=name
				row['id']=None
				pi = reservoir.Nutrients_res.create(**row)
				for iid in ids:
					iddict[iid]=pi.id
		return iddict

	def GetReservoir_Sed(self):
		default_sed={
			'sed_amt': 1,
			'd50': 10,
			'carbon': 0,
			'bd': 0,
			'sed_stl': 1,
			'stl_vel': 1
		}


		sed_dict={}
		for cment in self.watershed.catchments:
			if not CatchmentSetup.hasSWATReserv(cment): continue
			sed=default_sed.copy()

			sed_dict[cment.localsubbasinnr]=sed

		self.UpdateReservoirCoefs('sediment_res',sed_dict)

		sed_dict= {k: frozenset(x.items()) for k, x in sed_dict.items() }
		grouped_sed_dict = self.group_dict(sed_dict)


		iddict={}
		with self.project_db.atomic():
			for row, ids in grouped_sed_dict.items():
				# check common name
				name=f"sedres_{ids[0]:05d}"
				row=dict(row)
				row['name']=name
				row['id']=None
				pi = reservoir.Sediment_res.create(**row)
				for iid in ids:
					iddict[iid]=pi.id
		return iddict

	def GetReservoir_Hyd(self):
		from reservoir_dtl_template import reservoir_dtl_template
		minimal_outlow_modulus = settings.reservoirParams.get("Minimal_outflow")
		active_depth = settings.reservoirParams.get("Active_depth")
		ddays_default = settings.reservoirParams.get("Drying_days", 0)
		dfraction = settings.reservoirParams.get("Dry_fraction", 0.33)
		hyd_dict={}
		dtl_id_dict={}
		for cment in self.watershed.catchments:
			#if cment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir: continue
			#if not cment.hasReservoir(): continue
			if not CatchmentSetup.hasSWATReserv(cment): continue
			#if minimal_outlow_modulus != None and minimal_outlow_modulus>0.0:
			#	oflow = minimal_outlow_modulus*cment.totalarea/1000/86400.0
			#else:
			#	oflow = 0.0
			### active volume of reservoir
			## depth = 0;
			#volmult = 1.0

			#if cment.reservoirs.psa>0.0 and active_depth != None:
			#	depth = cment.reservoirs.pvol / cment.reservoirs.psa
			#	if depth>active_depth:
			#		volmult =active_depth/depth
			#		vnew = cment.reservoirs.pvol*volmult
			#		vmin = ddays / (1-dfraction+0.00001) * oflow /1e4 * 86400.0
			#		if vnew < vmin and cment.reservoirs.pvol>0.0:
			#			volmult = min(1.0, vmin/cment.reservoirs.pvol)
			oflow = cment.minimal_outlow(minimal_outlow_modulus)
			ddays = cment.get_coefficient('res_dtl','drying_days',ddays_default)
			volmult = cment.calc_volmult(active_depth,dfraction, oflow, ddays)
			maxoflow = cment.reservoirs.tot_volume * volmult * 1e4 * (1 - dfraction) / ddays / 86400.0 if ddays>0 else 10000

			#print(f'VOLMULT {cment.id} {volmult:.3f} {oflow:.3f} {maxoflow:.3f} {cment.reservoirs.psa:.1f} {cment.reservoirs.pvol:.1f} {cment.reservoirs.tot_area:.1f} {cment.reservoirs.tot_volume:.1f}')
			# check for area and volume overrides in coefficients
			area_ps = cment.get_coefficient('res_dtl','area_ps',cment.reservoirs.psa)
			area_es = cment.get_coefficient('res_dtl', 'area_es', cment.reservoirs.esa)
			vol_ps = cment.get_coefficient('res_dtl','vol_ps',cment.reservoirs.pvol*volmult)
			vol_es = cment.get_coefficient('res_dtl', 'vol_es', cment.reservoirs.evol*volmult)

			hyd_res = {
				#'id': i,
				#'name': res_name,
				'yr_op': 1,
				'mon_op': 1,
				'area_ps': area_ps,
				'vol_ps': vol_ps,
				'area_es': area_es,
				'vol_es': vol_es,
				'k': 0,
				'evap_co': 0.6,
				'shp_co1': 0,
				'shp_co2': 0
			}
			hyd_dict[cment.localsubbasinnr] = hyd_res

			minflow = min(oflow, maxoflow)
			releasedays=settings.reservoirReleasetime
			dfc = cment.coefficients
			if dfc is not None:
				dfc = dfc[dfc['table'] == 'res_dtl']
				for r in dfc.itertuples(index=False):
					if r.coefficient=="minflow":
						minflow = r.value
					elif r.coefficient=="releasedays":
						releasedays = r.value


			dtbl = D_table_dtl(r"res_rel.dtl")
			dtbl.set_tables("project")

			sdtl =  reservoir_dtl_template.format(name=f'res_dtl_{cment.localsubbasinnr}',
												  releasedays=releasedays,
												  minflow=minflow)
			lines_dtl = sdtl.split("\n")
			#print(lines_dtl)
			_, dtl = dtbl.read_table(lines_dtl, 0)
			dtl_id_dict[cment.localsubbasinnr]  = dtl.id

		self.UpdateReservoirCoefs('hydrology_res',hyd_dict)
		# hydrology.res without grouping
		iddict = {}
		with self.project_db.atomic():
			for id, row in hyd_dict.items():
				row['name'] = get_name("res", id, 2*len(self.watershed.catchments))
				pi =reservoir.Hydrology_res.create(**dict(row))
				iddict[id] = pi.id

		return iddict, dtl_id_dict




	def insert_reservoirs(self):
		"""
		Insert reservoir SWAT+ tables from GIS database.
		"""

		minimal_outlow_modulus = settings.reservoirParams.get("Minimal_outflow")
		active_depth = settings.reservoirParams.get("Active_depth")
		ddays_default = settings.reservoirParams.get("Drying_days", 0)
		dfraction = settings.reservoirParams.get("Dry_fraction", 0.33)

		hydres_dict, dtl_id_dict = self.GetReservoir_Hyd()
		nutres_dict = self.GetReservoir_Nut()
		sedres_dict = self.GetReservoir_Sed()


		om_water_ini_records=[]
		initial_res_records=[]
		reservoir_res = []
		reservoir_cons = []
		ctchmWithLakes = self.watershed.catchments_with_lakes
		#cnt = np.max([nr for nr,reserv in enumerate([c.reservoirs for c in self.watershed.catchments if c.hasReservoir()],start=1)])
		ctchmWithReservoir = self.watershed.catchments_with_reservoir
		#ctchmWithLakes = [c for c in self.watershed.catchments if c.hasReservoir()]
		#cnt = np.max([int(c.segment.id) for c in ctchmWithReservoir])
		cnt = 2* len(self.watershed.catchments) # len(ctchmWithReservoir)+len(ctchmWithLakes)
		

		

		reservoir.Weir_res.create(
				name='shape1',
				num_steps=24,
				disch_co=1,
				energy_co=150000,
				weir_wd=2,
				vel_co=1.75,
				dp_co=1
			)
		# SWAT+ editor d_table_dtl have no corps_med_res (manually added)
		#'corps_med_res' 'lt_reservoirs'
		default_res_rel = decision_table.D_table_dtl.get_or_none(
			decision_table.D_table_dtl.name == 'lt_reservoirs')
		default_res_rel_id = None
		if default_res_rel is not None:
			default_res_rel_id = default_res_rel.id
		i=1
		for cment in self.watershed.catchments:
			#if cment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir: continue
			#if not cment.hasReservoir(): continue
			if not CatchmentSetup.hasSWATReserv(cment): continue
			res_name =get_name("res", cment.localsubbasinnr, cnt)# get_name("res", i, cnt)

			#init = reservoir.Initial_res.create(
			#		'id': i,
			#		name='initres1',
			#		org_min=1#wini.id
			#		)
			#wini = Om_water_ini.create(name="")
			oflow = cment.minimal_outlow(minimal_outlow_modulus)
			ddays = cment.get_coefficient('res_dtl','drying_days',ddays_default)
			volmult = cment.calc_volmult(active_depth,dfraction, oflow, ddays)
			vol_ps = cment.get_coefficient('res_dtl','vol_ps',cment.reservoirs.pvol*volmult)

			omw_ini =Om_water_ini.get_default_data()[0]
			omw_ini.update(dict(
					id=i+1,
					name="omw_"+res_name,
					flo= vol_ps*1E4 #'vol_ps' in Reservoir_Hyd
					))
			om_water_ini_records.append(omw_ini)
			init = dict(
					id=i+1,
					name="iomw_"+res_name,
					org_min=omw_ini["id"]
					)
			initial_res_records.append(init)

			res_rel_id = dtl_id_dict.get(cment.localsubbasinnr, None)
			if res_rel_id is None:
				res_rel_id = default_res_rel_id

			res = {
				'id': i,
				'name': res_name,
				'rel': res_rel_id,
				'hyd': hydres_dict.get(cment.localsubbasinnr),
				'init': init["id"],
				'sed': sedres_dict.get(cment.localsubbasinnr, None),
				'nut': nutres_dict.get(cment.localsubbasinnr, None)
			}
			reservoir_res.append(res)

			res_con = {
				'res': i,
				'id': i,
				'name': res_name,
				'gis_id': cment.id,
				'lat': cment.centroidLonLat[1],
				'lon': cment.centroidLonLat[0],
				'elev': cment.elevation,
				'area': cment.reservoirs.psa,
				'ovfl': 0,
				'rule': 0
			}
			reservoir_cons.append(res_con)
			cment.swat.reserv_id = i
			i+=1
		db_lib.bulk_insert(self.project_db, Om_water_ini, om_water_ini_records)
		db_lib.bulk_insert(self.project_db, reservoir.Initial_res, initial_res_records)
		#db_lib.bulk_insert(self.project_db, reservoir.Hydrology_res, hydrology_res)
		db_lib.bulk_insert(self.project_db, reservoir.Reservoir_res, reservoir_res)
		db_lib.bulk_insert(self.project_db, connect.Reservoir_con, reservoir_cons)


	def insert_d_table(self, plant_name, compare_table_name):
		return SqliteSetup.insert_decision_table(plant_name, compare_table_name)

	@staticmethod
	def insert_decision_table(plant_name, compare_table_name):
		existing_table = decision_table.D_table_dtl.get_or_none(decision_table.D_table_dtl.name == compare_table_name)
		if existing_table is not None:
			new_d_tbl_name = 'pl_hv_{plant}'.format(plant=plant_name)
			curr_table = decision_table.D_table_dtl.get_or_none(decision_table.D_table_dtl.name == new_d_tbl_name)
			if curr_table is None:
				new_id = decision_table.D_table_dtl.insert(
					name=new_d_tbl_name,
					file_name='lum.dtl'
				).execute()

				for cond in existing_table.conditions:
					cond_id = decision_table.D_table_dtl_cond.insert(
						d_table=new_id,
						var=cond.var,
						obj=cond.obj,
						obj_num=cond.obj_num,
						lim_var=cond.lim_var,
						lim_op=cond.lim_op,
						lim_const=cond.lim_const
					).execute()

					for alt in cond.alts:
						decision_table.D_table_dtl_cond_alt.insert(
							cond=cond_id,
							alt=alt.alt
						).execute()
				
				for act in existing_table.actions:
					name = act.name
					if act.act_typ == 'plant':
						name = 'plant_{name}'.format(name=plant_name)
					
					option = act.option
					if act.option == 'corn' or act.option == 'wwht':
						option = plant_name

					if (act.act_typ == 'plant' or act.act_typ == 'harvest_kill') and act.const2 == 0:
						act.const2 = 1
					elif act.act_typ == 'harvest_kill' and (act.fp == 'null' or act.fp == '' or act.fp is None):
						act.fp = 'grain'

					act_id = decision_table.D_table_dtl_act.insert(
						d_table=new_id,
						act_typ=act.act_typ,
						obj=act.obj,
						obj_num=act.obj_num,
						name=name,
						option=option,
						const=act.const,
						const2=act.const2,
						fp=act.fp
					).execute()

					for oc in act.outcomes:
						decision_table.D_table_dtl_act_out.insert(
							act=act_id,
							outcome=oc.outcome
						).execute()
				return new_id
			else:
				return curr_table.id
		return None

	def insert_landuse(self):
		"""
		Insert default plant.ini and landuse.lum for any plants and urbans that don't already have one.
		"""
		lum_default_cal_group = None
		lum_default_mgt = None
		lum_default_cn2 = 5
		lum_default_cons_prac = 1
		lum_default_ov_mann = 2
		#distinct_lu = gis.Gis_hrus.select(gis.Gis_hrus.landuse).where((gis.Gis_hrus.landuse.is_null(False)) & (gis.Gis_hrus.landuse != 'NULL')).distinct()
		#lus = [item.landuse.lower() for item in distinct_lu]

		#for cment in self.watershed.catchments:
		#	for HRU in cment.HRUs:
		#		HRU
		#		lum_name = '{name}_lum'.format(name=lu)
		#		comm_name = '{name}_comm'.format(name=lu)
		lus = {}
		for cment in self.watershed.catchments:
			for HRU in cment.HRUs:
				lus[HRU.landuse.id]=HRU.landuse.code
		lus = [lu.lower() for lu in lus.values()]
		for lu in lus:
			try:
				plant = hru_parm_db.Plants_plt.get(hru_parm_db.Plants_plt.name ** lu)
				p_id = plant.id
				lum_name = '{name}_lum'.format(name=lu)
				comm_name = '{name}_comm'.format(name=lu)
				try:
					pcom = None
					ds_pi = ds_init.Plant_ini.get(ds_init.Plant_ini.name == comm_name)
					pi = init.Plant_ini.create(
						name=ds_pi.name,
						rot_yr_ini=ds_pi.rot_yr_ini
					)
					pcom = pi.id

					for p in ds_pi.plants:
						init.Plant_ini_item.create(
							plant_ini=pi.id,
							plnt_name=p_id,
							lc_status=p.lc_status,
							lai_init=p.lai_init,
							bm_init=p.bm_init,
							phu_init=p.phu_init,
							plnt_pop=p.plnt_pop,
							yrs_init=p.yrs_init,
							rsd_init=p.rsd_init
						)

					ds_m = ds_lum.Landuse_lum.get(ds_lum.Landuse_lum.name == lum_name)

					mgt_id = None
					new_d_table_id = None
					if plant.plnt_typ == 'warm_annual':
						new_d_table_id = self.insert_d_table(plant.name, 'pl_hv_corn')
					elif plant.plnt_typ == 'cold_annual':
						new_d_table_id = self.insert_d_table(plant.name, 'pl_hv_wwht')

					if new_d_table_id is not None:
						mgt_name = '{plant}_rot'.format(plant=plant.name)
						curr_mgt = lum.Management_sch.get_or_none(lum.Management_sch.name == mgt_name)
						if curr_mgt is not None:
							mgt_id = curr_mgt.id
						else:
							mgt_id = lum.Management_sch.insert(
								name = mgt_name
							).execute()
							lum.Management_sch_auto.insert(
								management_sch=mgt_id,
								d_table=new_d_table_id
							).execute()

					lum.Landuse_lum.create(
						name=ds_m.name,
						plnt_com=pcom,
						mgt=mgt_id,
						cn2=ds_m.cn2.id,
						cons_prac=ds_m.cons_prac.id,
						ov_mann=ds_m.ov_mann.id,
						cal_group=ds_m.cal_group
					)
				except ds_init.Plant_ini.DoesNotExist:
					pcom = None
					pi = init.Plant_ini.create(
						name='{name}_comm'.format(name=lu),
						rot_yr_ini=1
					)
					pcom = pi.id
					init.Plant_ini_item.create(
						plant_ini=pi.id,
						plnt_name=p_id,
						lc_status=0,
						lai_init=0,
						bm_init=0,
						phu_init=0,
						plnt_pop=0,
						yrs_init=0,
						rsd_init=10000
					)
					lum.Landuse_lum.create(
						name='{name}_lum'.format(name=lu),
						plnt_com=pcom,
						mgt=lum_default_mgt,
						cn2=lum_default_cn2,
						cons_prac=lum_default_cons_prac,
						ov_mann=lum_default_ov_mann,
						cal_group=lum_default_cal_group
					)
			except hru_parm_db.Plants_plt.DoesNotExist:
				try:
					u = hru_parm_db.Urban_urb.get(hru_parm_db.Urban_urb.name ** lu)

					lum.Landuse_lum.create(
						name='{name}_lum'.format(name=lu),
						urban=u.id,
						urb_ro='buildup_washoff',
						mgt=lum_default_mgt,
						cn2=49,
						cons_prac=lum_default_cons_prac,
						ov_mann=18,
						cal_group=lum_default_cal_group
					)
				except hru_parm_db.Urban_urb.DoesNotExist:
					raise ValueError('{name} does not exist in plants_plt or urban_urb, but is used as land use in your GIS HRUs.'.format(name=lu))
		lum_dict = {}
		for lu in lus:
			l = lum.Landuse_lum.get(lum.Landuse_lum.name.contains(lu))
			lum_dict[lu] = l.id
		return lum_dict

	def HruDict(self):
		hruinfodict={}
		defaultmgtproj = self.watershed.project.mgtproj  ## management project object
		# dictionaries for caching of db operations
		plants={}
		urbans={}
		cn2s={}
		soilsdict={}
		urbanplant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == settings.SWAT2012DB.URBAN_PLANT_CODE)
		for cment in self.watershed.catchments:
			for hru in cment.HRUs:
				hruid = hru.HRUnumWatershed
				mgtproj = hru.cropmanagement if hru.cropmanagement != None else defaultmgtproj # HRU can have different cropmanagement obj
				hruinfodict[hruid]={'hru':hru, 'mgtproj':mgtproj, 'cmentnr':cment.localsubbasinnr}
				if hru.landuse.code in mgtproj.data:
					mgtdata = mgtproj.data[hru.landuse.code]
					# print('XXX', hru.landuse.code, mgtdata.plantcode)
					swat_id=hru.landuse.code if mgtdata.plantcode=="" or  mgtdata.plantcode is None or pd.isnull(mgtdata.plantcode) else mgtdata.plantcode
					if swat_id in plants:
						plant = plants[swat_id]
					else:
						plant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == swat_id)
						plants[swat_id] = plant
					if swat_id in urbans:
						urban = urbans[swat_id]
					else:
						urban = hru_parm_db.Urban_urb.get_or_none(hru_parm_db.Urban_urb.name == swat_id)
						urbans[swat_id]=urban
					if urban is not None:
						plant = urbanplant
					#if plant is None:
					#	plant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == settings.SWAT2012DB.URBAN_PLANT_CODE)
					hruinfodict[hruid]['plant'] = plant
					hruinfodict[hruid]['urban'] = urban

					plist = {}
					if getattr(mgtdata, 'plantcommunity', None) is not None:
						# plant communities
						for pcode in mgtdata.plantcommunity:
							if pcode not in plants:
								plant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == pcode)
								if plant is not None:
									plants[pcode] = plant
							else:
								plant = plants[pcode]
							if plant is not None:
								plist[pcode] = plant
					else:
						print('PLANTCOMMUNITY WARNING',  hruid, hru.landuse.code, swat_id)

					if urban is not None:
						plist[swat_id] = urbanplant
					hruinfodict[hruid]['plantcommunity'] = plist

					if hru.landuse.code in cn2s:
						baseCN = cn2s[hru.landuse.code]
					else:
						baseCN = lum.Cntable_lum.get_or_none(name=hru.landuse.code)
						cn2s[hru.landuse.code] = baseCN
					hruinfodict[hruid]['CN']=baseCN
				if hru.soil.code in soilsdict:
					soil = soilsdict[hru.soil.code]
				else:
					soil_a = soils.Soils_sol.get(name=hru.soil.code)
					soil=model_to_dict(soil_a)
					soil_layers=list(soil_a.layers.order_by(soils.Soils_sol_layer.layer_num).dicts())
					#soil['nlayers']=len(soil_layers)
					soil['layers']=[]
					for i in range(len(soil_layers)):
						del soil_layers[i]['id']
						del soil_layers[i]['soil']
						soil['layers'].append(soil_layers[i])
						#for k, v in soil_layers[i]:
					#		if k!='id' and k!='soil_id':
					#			soil[k+'_'+str(i+1)] = v
					soilsdict[hru.soil.code]=soil
				hruinfodict[hruid]['soil'] = soil


# sort by catchment
		hruinfodict=dict(sorted(hruinfodict.items(), key=lambda x: (x[1]['cmentnr'], x[0])))
		return hruinfodict



	def GetHRUPlant_ini(self, hrudict):
		plant_ini_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			plant = hruinfo.get('plant')
			plantcommunity = hruinfo.get('plantcommunity')
			mgtproj=hruinfo['mgtproj']
			if plant is not None:
					plant_list = []
					mgtdata = mgtproj.data[hru.landuse.code]
					for plantcode, plant in plantcommunity.items():
						plant_ini={
							'plnt_name_id': plant.id,
							'lc_status': 0,
							'lai_init': 0,
							'bm_init': 0,
							'phu_init': 0,
							'plnt_pop': 0,
							'yrs_init': 0,
							'rsd_init': 0
						}
						groupcode = mgtdata.luclass.upper()
						if groupcode in settings.agriculturalgroups:
							if groupcode == settings.groupCodePasture:
								## pastures - set growing
								plant_ini['lc_status']=1
								# row["PLANT_ID"]  # PLANT_ID already set in function FillMGTParameters
								plant_ini["bm_init"] = settings.management_vars["past_bioinit"]  ## initial dry biomass
								#row["phu_init"] = mgtdata.PHU if mgtdata.PHU != None else settings.management_vars["past_phu_init"]  ##  pasture  PHU
								# TODO understand how to translate PHUs to fractions of PHUs
								plant_ini["phu_init"] = settings.management_vars["past_phu_init"]  ##  pasture  PHU
								# TODO if HRU has different plants from hru.landuse.code - necessary for measure calculations
							elif not isnull(mgtdata.PHU) and (mgtdata.plantcode == plantcode or (mgtdata.plantcode == "" and hru.landuse.code == plantcode)) :  ## winter crops - set PHU and growing flag
								hulist = self.lucodes_plants[hru.landuse.code].get(plant.name)
								plant_ini['lc_status'] = 1 # growing flag
								plant_ini["phu_init"] = mgtdata.PHU/list(hulist)[0] if not isnull(hulist) else 0.5  # DONE understand how to translate PHUs to fractions of PHUs mgtdata.PHU
								# DONE if HRU has different plants from hru.landuse.code - necessary for measure calculations
						elif groupcode == settings.groupCodeForest:
							## forests
							plant_ini['lc_status'] = 1  # growing flag
							if hru.landuse.code in mgtproj.forestBiomass:
								plant_ini["bm_init"] = mgtproj.forestBiomass[hru.landuse.code]  ## initial dry biomass
							else:
								plant_ini["bm_init"] = settings.management_vars["frst_bioinit"]  ## initial dry biomass
							plant_ini["phu_init"] = settings.management_vars["frst_phu_init"]  ##  # TODO understand how to translate PHUs to fractions of PHUs mgtdata.PHU
							plant_ini["yrs_init"] = 1.0 ## assume mature forest - previous model and SWAT 2012 assumed it
							# TODO if HRU has different plants from hru.landuse.code - necessary for measure calculations
						elif groupcode == settings.groupCodeWetland:
							plant_ini['lc_status']  =1  # growing flag
							# row["PLANT_ID"]  # PLANT_ID already set in function FillMGTParameters
							if hru.landuse.code in mgtproj.forestBiomass:
								plant_ini["bm_init"] = mgtproj.forestBiomass[hru.landuse.code]  ## initial dry biomass
							else:
								plant_ini["bm_init"] = settings.management_vars["wetl_bioinit"]  ## initial dry biomass
							plant_ini["phu_init"] = settings.management_vars["wetl_phu_init"]  ##  wetland  PHU
						elif groupcode in (settings.groupCodeBarren, settings.groupCodeUrban):
							plant_ini['lc_status']  =1  # growing flag
							plant_ini["bm_init"] = settings.management_vars["past_bioinit"]
							plant_ini["phu_init"] = settings.management_vars["past_phu_init"]  ##  pasture  PHU
						plant_list.append(plant_ini)
					plant_ini_dict[hruid]=plant_list

		plant_ini_dict= {k: frozenset([frozenset(y.items()) for y in x]) for k, x in plant_ini_dict.items() }

		grouped_plant_ini_dict = self.group_dict(plant_ini_dict)

		iddict = {}
		for rowlist, ids in grouped_plant_ini_dict.items():
			# check common name
			hru = hrudict[ids[0]]['hru']
			name=f"{hru.landuse.code}_{ids[0]:05d}"
			pi = init.Plant_ini.create(name=name, rot_yr_ini=1)
			for row in rowlist:
				data=dict(row)
				data['plant_ini_id']=pi.id
				init.Plant_ini_item.create(**data)
			for iid in ids:
				iddict[iid] = pi.id
		return iddict #plant_ini_dict


	def GetHRU_managementOps(self, hrudict):
		defaultmgtproj = self.watershed.project.mgtproj  ## management project object
		plant_ops_dict={}
		print('Getting management ops')
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			plant = hruinfo.get('plant')
			mgtproj=hruinfo['mgtproj']
			if plant is not None:

					plant_ops=[]
					mgtdata = mgtproj.data[hru.landuse.code]
					groupcode = mgtdata.luclass.upper()
					if groupcode in settings.agriculturalgroups:
						## agricultural land use group
						fert = mgtproj.getFertAmountHRU(hru)  ## amount of mineral fertilizer
						#fert = (0,0)
						if fert == None:
							fert = (0.0, 0.0)
						manure = mgtproj.getManureAmountHRU(hru)  ## amount of manure
						#manure = (0.0, 0.0)
						if manure == None:
							manure = (0.0, 0.0)
						fertApplicationType = getattr(hru, "fertApplicationType", None)

						#                    print hru.id,largefarmfraction
						operations = mgtdata.operations
						for opnpk in sorted(operations):
							row = {"hu_sch":0,"mon":0,"day":0,"op_data3":0}
							op = operations[opnpk]
							hu = op[1]
							if type(hu) is tuple:
								row['mon']=hu[0]
								row['day'] = hu[1]
							else:
								row["hu_sch"] = hu
							value_string = op[4] if len(op) > 4 else None
							value_string = value_string if not isnull(value_string) else None
							## planting
							if (op[0] == "P") and (groupcode == settings.groupCodeAgriculture):
								plantcode = hru.landuse.code if value_string is None else value_string
								hu = op[2]
								plantname = op[4]#self.plants_heatunits.get((plantcode, hu))
								row["op_typ"] = 'plnt'
								## set here crop code, plant_ID will at the end of the function by update sql statement
								row['op_data1'] = plantname if plantname is not None else plantcode
							## mineral phosphorus application
							elif (op[0] == "Phos") and (fert != None) and (fert[1] > 0.0):
								row["op_typ"] = 'fert'
								row["op_data1"] = settings.management_vars["ID_MineralP"]
								if value_string is not None:
									fert_override = mgtproj.getFertAmountHRU(hru, landusecode=value_string.upper())
									row["op_data3"] = fert_override[1] * op[2]  ## amount of fertilizer multiplied by fraction
								else:
									row["op_data3"] = fert[1] * op[2]  ## amount of fertilizer multiplied by fraction
								row["op_data2"] =  fertApplicationType if fertApplicationType is not None else \
									settings.management_vars["chem_app"] if isnull(op[4]) else op[4]
							## mineral nitrogen application
							elif (op[0] == "Nitr") and (fert != None) and (fert[0] > 0.0):
								row["op_typ"] = 'fert'
								row["op_data1"] = settings.management_vars["ID_MineralN"]
								if value_string is not None:
									fert_override = mgtproj.getFertAmountHRU(hru, landusecode=value_string.upper())
									row["op_data3"] = fert_override[0] * op[2]  ## amount of fertilizer multiplied by fraction
								else:
									row["op_data3"] = fert[0] * op[2]  ## amount of fertilizer multiplied by fraction
								row["op_data2"] =  fertApplicationType if fertApplicationType is not None else \
									settings.management_vars["chem_app"] if isnull(op[4]) else op[4]
							elif (op[0] == "Cfert") and (fert != None) and (fert[0] > 0.0):  ## continuos fertilization
								# TODO overcome that continuous fertilization is not implemented in SWAT+
								row["op_typ"] = 'fert'
								row["op_data1"] = settings.management_vars["ID_MineralN"]
								if value_string is not None:
									fert_override = mgtproj.getFertAmountHRU(hru, landusecode=value_string.upper())
									row["op_data3"] = fert_override[0] * op[2]  ## amount of fertilizer multiplied by fraction
								else:
									row["op_data3"] = fert[0] * op[2]  ## amount of fertilizer multiplied by fraction
								row["op_data2"] =  fertApplicationType if fertApplicationType is not None else settings.management_vars["chem_app"] if isnull(op[4]) else op[4]
							elif (op[0] == "Manure") and (manure != None) and (manure[0] > 0.0):
								row["op_typ"] = 'fert'
								row["op_data1"] = settings.management_vars["ID_Manure"]
								row["op_data3"] = manure[0] * op[2]  ## amount of fertilizer multiplied by fraction, manure is in Nitrogen units!
								row["op_data2"] =  settings.management_vars["chem_app"] if isnull(op[4]) else op[4]
							elif op[0] == "H":
								if groupcode == settings.groupCodeAgriculture:
									## harvest&kill for agricultural (not pastures)
									row["op_typ"] = 'hvkl'
									row["op_data1"]=hru.landuse.code if isnull(op[2]) else op[2]
									row["op_data2"]=settings.management_vars["harvopname"] if isnull(op[4]) else op[4]
								#                            elif groupcode==settings.groupCodePastures: ## hay cutting on pastures
							elif op[0] == "K":
								if groupcode == settings.groupCodeAgriculture:
									## kill for agricultural (not pastures)
									row["op_typ"] = 'kill'
									row["op_data1"]=hru.landuse.code if isnull(op[2]) else op[2]
							elif op[0] == "T":
								## tillage operation
								row["op_typ"] = 'till'
								top = int(op[2]) - 1  ## tillage identifiers from 1 in db, but from 0 in settings.management_vars["ID_Tillage"]
								row["op_data1"] = settings.management_vars["ID_Tillage"][top]  ## tillage name from till table in SWAT_DB
							elif op[0] == "HO":  ## harvest only
								row["op_typ"] = 'harv'
								row["op_data1"] = hru.landuse.code if isnull(op[2])  else op[2]
								row["op_data2"] = settings.management_vars["harvopname"] if isnull(op[4]) else op[4]
							elif op[0] == "Mowing":
								row["op_typ"] = 'harv'  ## harvest only operation for hay cutting
								row["op_data1"] = hru.landuse.code if isnull(op[2])  else op[2]
								row["op_data2"] = settings.management_vars["mowingopname"] if isnull(op[4]) else op[4]
							elif op[0] == "Pest" and op[4] is not None: #pesticide application
								print("PEST", op)
								row["op_typ"] = 'pest'
								row["op_data1"] = op[4]
								row["op_data2"] = "foliar"
								row["op_data3"] = op[2]
							elif op[0] == "E":  ## end of the year
								row["op_typ"] = 'skip'
							#                        print "CMENT:" ,cment.localsubbasinnr, hru.HRUnumSubbasin
							#                        print "MANAGEMENT OP:", row
							if row.get("op_typ") is not None:
								#                            print row
								plant_ops.append(row)
					if len(plant_ops)>0:
						# the end year operation must always be included!!
						if next((x for x in plant_ops if x['op_typ']=='skip'), None) is None:
							row={}
							row = {"hu_sch": 0, "mon": 0, "day": 0, "op_data3": 0}
							row['op_typ']='skip'
							plant_ops.append(row)
						plant_ops_dict[hruid]=plant_ops


		print('Grouping management ops')
		# see https://stackoverflow.com/a/46813234
		plant_ops_dict = {k: frozenset((tuple([frozenset(x.items()) for x in plant_ops]),)) for k, plant_ops in plant_ops_dict.items()}
		grouped_plant_ops_dict = self.group_dict(plant_ops_dict)
		print('Inserting management ops')

		iddict = {}
		with self.project_db.atomic():
			for row, ids in grouped_plant_ops_dict.items():
				# check common name
				hru = hrudict[ids[0]]['hru']
				name=f"{hru.landuse.code}_{ids[0]:05d}"
				pi = lum.Management_sch.create(name=name)
				plant_ops = tuple(row)[0]
				i=1
				for op in plant_ops:
					data=dict(op)
					data['order']=i
					data['management_sch_id']=pi.id
					lum.Management_sch_op.create(**data)
					i=i+1
				for iid in ids:
					iddict[iid] = pi.id

		return iddict #plant_ini_dict

	def UpdateCoefficient(self, data, coefficient, type, value):
		if coefficient in data:
			if type=='V':
				data[coefficient]=value
			elif type=='R':
				data[coefficient] = data[coefficient]*(1+value)

	def updateWatershedCoefficients(self):
		if self.watershed.coefficients is not None:
			params_bsn = model_to_dict(Parameters_bsn.select().first())
			df=self.watershed.coefficients
			df=df[df['table']=='parameters_bsn']
			for r in df.itertuples(index=False):
				self.UpdateCoefficient(params_bsn, r.coefficient, r.type, r.value)
			Parameters_bsn.update(**params_bsn).execute()
			codes_bsn = model_to_dict(Codes_bsn.select().first())
			df=self.watershed.coefficients
			df=df[df['table']=='codes_bsn']
			for r in df.itertuples(index=False):
				self.UpdateCoefficient(codes_bsn, r.coefficient, r.type, r.value)
			Codes_bsn.update(**codes_bsn).execute()

	def UpdateHRUCoefficient(self, hrudict, table, valuedict):
		# update coefficients, use fact that hrudict is sorted by catchment local nr
		cmentnr = -1
		dfc = None
		for hruid, hruinfo in hrudict.items():
			if hruinfo['cmentnr']!=cmentnr:
				dfc = None
				cmentnr = hruinfo['hru'].catchment.localsubbasinnr
				dfc = hruinfo['hru'].catchment.coefficients
				if dfc is not None:
					dfc = dfc[dfc['table'] == table]
					coeflist=[]
					for r in dfc.itertuples(index=False):
						coeflist.append((r.coefficient, r.type, r.value))

			if dfc is not None:
				for coefficient, type, value in coeflist:
					self.UpdateCoefficient(valuedict[hruid], coefficient, type, value)

	def UpdateHRUSoilCoefficient(self, hrudict, table, valuedict):
		# update coefficients, use fact that hrudict is sorted by catchment local nr
		cmentnr = -1
		dfc = None
		for hruid, hruinfo in hrudict.items():
			if hruinfo['cmentnr']!=cmentnr:
				dfc = None
				cmentnr = hruinfo['hru'].catchment.localsubbasinnr
				dfc = hruinfo['hru'].catchment.coefficients
				if dfc is not None:
					dfc = dfc[dfc['table'] == table]
					coeflist=[]
					for r in dfc.itertuples(index=False):
						coeflist.append((r.coefficient, r.type, r.value))
			if dfc is not None:
				for coefficient, type, value in coeflist:
					for layer in valuedict[hruid]['layers']:
						self.UpdateCoefficient(layer, coefficient, type, value)

	def GetHRUSnow(self, hrudict):
		#TODO to configuration
		default_snow_name = 'snow001'
		table='snow_sno'
		default_snow = hru_parm_db.Snow_sno.get(name=default_snow_name)
		default_snow = model_to_dict(default_snow)
		cment_snow_dict={}
		for cment in self.watershed.catchments:
			cmentsnow=default_snow.copy()
			dfc = cment.coefficients
			if dfc is not None:
				dfc = dfc[dfc['table'] == table]
				for r in dfc.itertuples(index=False):
					self.UpdateCoefficient(cmentsnow, r.coefficient, r.type, r.value)
			cment_snow_dict[cment.localsubbasinnr]=cmentsnow
		cment_snow_dict= {k: frozenset(x.items()) for k, x in cment_snow_dict.items() }
		grouped_cment_snow_dict = self.group_dict(cment_snow_dict)

		# unique snow parameters per catchment
		cdict={}
		with self.project_db.atomic():
			for row, ids in grouped_cment_snow_dict.items():
				# check common name
				name=f"sn_{ids[0]:05d}"
				row=dict(row)
				row['name']=name
				row['id']=None
				print('SN:',name)
				pi = hru_parm_db.Snow_sno.create(**row)
				for iid in ids:
					cdict[iid]=pi.id
		iddict = {}
		for hruid, hruinfo in hrudict.items():
			cid = hruinfo['hru'].catchment.localsubbasinnr
			iddict[hruid] = cdict[cid]
		return iddict



	def GetHRUSoil(self, hrudict):
		import copy
		t1=time.time()
		soil_dict={}
		for hruid, hruinfo in hrudict.items():
			#hru = hruinfo['hru']
			baseSoil = hruinfo['soil']
			soil_dict[hruid]=copy.deepcopy(baseSoil)
		# Soil parameter changes due to calibration and regional parameters
		self.UpdateHRUSoilCoefficient(hrudict, 'soils_sol', soil_dict)

		for k,v in soil_dict.items():
			v['layers']=frozenset(tuple(frozenset(l.items()) for l in v['layers']))
		soil_dict= {k: frozenset(x.items()) for k, x in soil_dict.items() }
		grouped_soil_dict = self.group_dict(soil_dict)

		iddict = {}
		with self.project_db.atomic():

			for row, ids in grouped_soil_dict.items():
				# check common name
				hru = hrudict[ids[0]]['hru']
				name=f"{hru.soil.code}_{ids[0]:05d}"
				row=dict(row)
				rowsoil = {k: v for k,v in row.items() if k!='layers'}
				rowsoil['name']=name
				rowsoil['id']=None
				pi = soils.Soils_sol.create(**rowsoil)
				i = 1
				for layer in row['layers']:
					data = dict(layer)
					data['id']=None
					data['soil_id'] = pi.id
					soils.Soils_sol_layer.create(**data)
					i = i + 1
				for iid in ids:
					iddict[iid] = pi#.id
		print('TT:',time.time()-t1)
		return iddict


	def GetHRU_CN(self, hrudict):
		t1=time.time()
		cn_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			if hru.landuse.code is not None:
				baseCN=hruinfo.get('CN')
				if baseCN is not None:
					cndata={'cn_a':baseCN.cn_a,'cn_b':baseCN.cn_b,'cn_c':baseCN.cn_c,'cn_d':baseCN.cn_d}
				else:
					cndata=settings.management_vars['cn_default']
				cn_dict[hruid]=cndata

		# CN changes due to calibration and regional parameters
		self.UpdateHRUCoefficient(hrudict, 'cntable_lum', cn_dict)

		cn_dict= {k: frozenset(x.items()) for k, x in cn_dict.items() }
		grouped_cn_dict = self.group_dict(cn_dict)


		iddict = {}
		with self.project_db.atomic():
			for row, ids in grouped_cn_dict.items():
				# check common name
				hru = hrudict[ids[0]]['hru']
				name=f"{hru.landuse.code}_{ids[0]:05d}"
				pi = lum.Cntable_lum.create(name=name, **dict(row))
				for iid in ids:
					iddict[iid] = pi.id
		print('TT:',time.time()-t1)
		return iddict

	def GetHRU_Urban(self, hrudict):
		defaultmgtproj = self.watershed.project.mgtproj  ## management project object
		urban_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			urban = hruinfo.get('urban')
			mgtproj=hruinfo['mgtproj']
			if urban is not None:
				urban_dict[hruid]=urban.id
		return urban_dict

	def group_dict(self, test_dict):
		import collections
		res = collections.defaultdict(list)
		for key, val in sorted(test_dict.items()):
			res[val].append(key)
		return res

	def GetHRU_OVN(self, hrudict):
		# TODO ov_mann for calibration
		engine= settings.pg_engine()
		sqltxt="SELECT * FROM {tbl}".format(
			tbl=PG_helper.getCompleteTableName(settings.Fert.LANDUSEPROPS))
		df_ovn = pd.read_sql(sqltxt, engine)
		df_ovn=df_ovn.set_index('swat_id')
		del engine

		ovn_default = lum.Ovn_table_lum.get_or_none(name=settings.management_vars["lum_default_ov_mann"])
		# cache
		ovns={}
		for r in df_ovn.itertuples(index=True):
			ovn = lum.Ovn_table_lum.get_or_none(name=r.ov_mann_name)
			ovns[r[0]]=ovn
		ovn_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			#plant = hruinfo.get('plant')
			#urban = hruinfo.get('urban')
			#mgtproj=hruinfo['mgtproj']
			dname=hru.landuse.code #urban.name if urban is not None else plant.name if plant is not None else None
			if dname is not None:
				ovn = ovns.get(dname, ovn_default)
				if ovn is not None:
					ovn_dict[hruid]=ovn.id
		return ovn_dict

	def GetHRU_ConsPrac(self, hrudict):
		engine= settings.pg_engine()
		sqltxt="SELECT * FROM {tbl}".format(
			tbl=PG_helper.getCompleteTableName(settings.Fert.LANDUSEPROPS))
		df_ovn = pd.read_sql(sqltxt, engine)
		df_ovn=df_ovn.set_index('swat_id')
		del engine
		consprac_default = lum.Cons_prac_lum.get_or_none(name=settings.management_vars["lum_default_cons_prac"])
		# cache
		conspracs={}
		for r in df_ovn.itertuples(index=True):
			ovn = lum.Cons_prac_lum.get_or_none(name=r.cons_prac_name)
			conspracs[r[0]]=ovn


		consprac_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			dname=hru.landuse.code #urban.name if urban is not None else plant.name if plant is not None else None
			if dname is not None:
				consprac = conspracs.get(dname, consprac_default)
				if consprac is not None:
					consprac_dict[hruid]=consprac.id


		return consprac_dict

	def GetHRU_Tile(self, hrudict):
		# TODO tile parameters for calibration
		# cache
		soil_objs={}
		tile_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			plant = hruinfo.get('plant')
			urban = hruinfo.get('urban')
			mgtproj=hruinfo['mgtproj']

			if hru.drainedfraction > settings.Drainage.LIMREL:
				row = {}
				row["dp"] = settings.Drainage.DDRAIN
				row["lag"] = settings.Drainage.GDRAIN
				row["t_fc"] = settings.Drainage.TDRAIN / hru.drainedfraction

				row["rad"] = settings.Drainage.SDR["RE"]
				row["drain"] = settings.Drainage.SDR["DRAIN_CO"]
				row["pump"] = settings.Drainage.SDR["PC"]
				row["lat_ksat"] = settings.Drainage.SDR["LATKSATF"]
				# ????? row["SSTMAXD"] = settings.Drainage.SDR["SSTMAXD"] ?????
				if hru.soil.code in soil_objs:
					soil = soil_objs[hru.soil.code]
				else:
					soil = soils.Soils_sol.get_or_none(soils.Soils_sol.name == hru.soil.code)
					soil_objs[hru.soil.code] = soil
				hydgrp = soil.hyd_grp if soil is not None else 'A'
				row['dist'] = settings.Drainage.SDR["SDRAIN"].get(hydgrp)

				if getattr(hru, 'tiledrain', None) and hru.tiledrain is not None: # tiledrains for measures
					for c in ["dp", "lag", "t_fc", "rad", "drain", "pump", "lat_ksat", "dist"]:
						row[c] = getattr(hru.tiledrain, c, row[c])
				tile_dict[hruid]=row

		tile_dict= {k: frozenset(x.items()) for k, x in tile_dict.items() }
		grouped_tile_dict = self.group_dict(tile_dict)
		iddict = {}
		with self.project_db.atomic():
			for row, ids in grouped_tile_dict.items():
				# check common name
				hru = hrudict[ids[0]]['hru']

				data=dict(row)
				name=f"{ids[0]:05d}"
				pi = structural.Tiledrain_str.create(name=name, **data)
				for iid in ids:
					iddict[iid] = pi.id
		return iddict

	def GetHRU_FilterStrip(self, hrudict):
		# ??? FILTERW approachh not any more available in SWAT+, only VFSI approach
		filterstrip_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			mgtproj=hruinfo['mgtproj']
			if getattr(hru, 'filterstrip', None) and hru.filterstrip is not None: # filterstrips for measures
				row = {}
				row["flag"] = 1
				row["fld_vfs"] = getattr(hru.filterstrip,"fld_vfs",10)
				row["con_vfs"] = getattr(hru.filterstrip,"con_vfs",0.5)
				row["cha_q"] = getattr(hru.filterstrip,"cha_q",0)
				filterstrip_dict[hruid]=row
			elif hru.catchment.filter_ratio != None: # default filterstrips from catchment river data
				row = {}
				row["flag"] = 1 if settings.BufferZone.FILTERSTRIP_USE_VFSI else 0
				row["fld_vfs"] = hru.catchment.filter_ratio
				row["con_vfs"] = 0.5
				row["cha_q"] = 0.0
				filterstrip_dict[hruid]=row


		filterstrip_dict= {k: frozenset(x.items()) for k, x in filterstrip_dict.items() }
		grouped_filterstrip_dict = self.group_dict(filterstrip_dict)

		iddict = {}
		with self.project_db.atomic():
			for row, ids in grouped_filterstrip_dict.items():
				# check common name
				hru = hrudict[ids[0]]['hru']
				data=dict(row)

				name=f"fs{hru.catchment.id}_{ids[0]:05d}"
				pi = structural.Filterstrip_str.create(name=name, **data)
				for iid in ids:
					iddict[iid] = pi.id
		return iddict

	def GetHRU_GrassedWaterway(self, hrudict):
		ww_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			mgtproj=hruinfo['mgtproj']
			if getattr(hru,'grassedwaterway', None) and hru.grassedwaterway is not None:
				row = {}
				#row["name"] = getattr(hru.grassedwaterway, "name", "ww")
				row["flag"] = 1
				row["mann"] = getattr(hru.grassedwaterway, "mann", 0.05)
				row["sed_co"] = getattr(hru.grassedwaterway, "sed_co", 0.02)
				row["dp"] = getattr(hru.grassedwaterway, "dp", 0.75)
				row["wd"] = getattr(hru.grassedwaterway, "wd", 3)
				row["len"] = getattr(hru.grassedwaterway, "len", 0.75)
				row["slp"] = getattr(hru.grassedwaterway, "slp", 0.035)
				row["description"] = getattr(hru.grassedwaterway, "description", "")
				ww_dict[hruid]=row


		ww_dict= {k: frozenset(x.items()) for k, x in ww_dict.items() }
		grouped_ww_dict = self.group_dict(ww_dict)

		iddict = {}
		with self.project_db.atomic():
			for row, ids in grouped_ww_dict.items():
				# check common name
				hru = hrudict[ids[0]]['hru']
				data=dict(row)
				name=f"ww{ids[0]:05d}"
				pi = structural.Grassedww_str.create(name=name, **data)
				for iid in ids:
					iddict[iid] = pi.id
		return iddict

	def Get_managed_drainage(self, hrudict, lumdict):
		dtl_dict = {}
		for hruid, hruinfo in hrudict.items():
			if hruid in lumdict:
				hru = hruinfo['hru']
				mgt_sch_id = lumdict[hruid]
				if getattr(hru, 'tiledraindecisiontable', None) and hru.tiledraindecisiontable is not None:
					dtl_dict[hruid] = hru.tiledraindecisiontable
		# this line not necessary unless dtl_dict is dict = {k: frozenset(x.items()) for k, x in dtl_dict.items()}
		grouped_dtl_dict = self.group_dict(dtl_dict)

		for row, ids in grouped_dtl_dict.items():
			dtbl = D_table_dtl(r"lum.dtl")
			dtbl.set_tables("project")
			sdtl =  row.format()
			lines_dtl = sdtl.split("\n")
			_, dtl = dtbl.read_table(lines_dtl, 0)
			for hruid in ids:
				if hruid in lumdict:
					mgt_sch_id = lumdict[hruid]
					lum.Management_sch_auto.insert(
						management_sch_id=mgt_sch_id,
						d_table_id=dtl.id
					).execute()

			pass



	def Get_Lum_decision_tables(self, hrudict, lumdict):
		# managed drainage
		self.Get_managed_drainage(hrudict, lumdict)

	def GetHRU_landuse(self, hrudict):
		print('Getting plantini')
		plant_ini_dict=self.GetHRUPlant_ini(hrudict)
		print('Getting management ops')
		plant_ops_dict=self.GetHRU_managementOps(hrudict)
		print('Getting management decision tables')
		self.Get_Lum_decision_tables(hrudict, plant_ops_dict)
		print('Getting CN2')
		cn_dict = self.GetHRU_CN(hrudict)
		print('Getting urban')
		urban_dict=self.GetHRU_Urban(hrudict)
		print('Getting ovn')
		ovn_dict=self.GetHRU_OVN(hrudict)
		consprac_dict=self.GetHRU_ConsPrac(hrudict)
		print('Getting tile')
		tile_dict=self.GetHRU_Tile(hrudict)
		print('Getting filter strips')
		filterstrip_dict=self.GetHRU_FilterStrip(hrudict)
		print('Getting grassed waterways')
		grassedwaterway_dict = self.GetHRU_GrassedWaterway(hrudict)
		result={}
		with self.project_db.atomic():
			for cment in self.watershed.catchments:
				for HRU in cment.HRUs:
					hruid = HRU.HRUnumWatershed
					urbanid=urban_dict.get(hruid)
					urb_ro = settings.management_vars["default_urban_runoff"] if urbanid is not None else None
					id=lum.Landuse_lum.create(
						name='lum_{:05d}'.format(hruid),
						plnt_com=plant_ini_dict.get(hruid),
						mgt=plant_ops_dict.get(hruid),
						cn2=cn_dict.get(hruid),
						urban_id = urbanid,
						urb_ro= urb_ro,
						cons_prac=consprac_dict.get(hruid),
						ov_mann=ovn_dict.get(hruid),
						tile_id=tile_dict.get(hruid),
						vfs_id = filterstrip_dict.get(hruid),
						grww_id = grassedwaterway_dict.get(hruid),
						# cal_group=lum_default_cal_group
					)

					result[hruid]=id
		return result

	def WetlandInitial(self):
		res_rel = decision_table.D_table_dtl.get_or_none(decision_table.D_table_dtl.name == 'wetland')
		res_rel_id = None
		if res_rel is not None:
			res_rel_id = res_rel.id

		winit = reservoir.Initial_res.create(
			name='initwet1',
			org_min=1
		)
		wnut = reservoir.Nutrients_res.create(
			name='nutwet1',
			mid_start=5,
			mid_end=10,
			mid_n_stl=5.5,
			n_stl=5.5,
			mid_p_stl=10,
			p_stl=10,
			chla_co=1,
			secchi_co=1,
			theta_n=1,
			theta_p=1,
			n_min_stl=0.1,
			p_min_stl=0.01
		)
		wsed = reservoir.Sediment_res.create(
			name='sedwet1',
			sed_amt=1,
			d50=10,
			carbon=0,
			bd=0,
			sed_stl=1,
			stl_vel=1
		)
		return res_rel_id, winit.id, wnut.id, wsed.id

	def GetHRUField(self):
		hru_Field_dict={}
		fields_count = len(self.watershed.catchments) + self.watershed.HRUcount +1;
		fields = []
		for cment in self.watershed.catchments:
			if not cment.hasHRUs(): continue
			field_id = len(self.watershed.catchments)+1+ cment.localsubbasinnr
			field = {
				'id': field_id,
				'name': get_name('fld_hru', field_id, fields_count),
				'len': 500,
				'wd': 100,
				'ang': 30
			}
			fields.append(field)
			for HRU in cment.HRUs:
				#TODO read field parameters from data
				# field_id = len(self.watershed.catchments)+1+ HRU.HRUnumWatershed
				# field = {
				# 	'id': field_id,
				# 	'name': get_name('fld_hru', field_id, fields_count),
				# 	'len': 500,
				# 	'wd': 100,
				# 	'ang': 30
				# }
				#fields.append(field)
				hruid = HRU.HRUnumWatershed
				hru_Field_dict[hruid] = field_id
		db_lib.bulk_insert(self.project_db, hydrology.Field_fld, fields)
		return hru_Field_dict

	def GetWetland(self):
		def hyd_wet_default(**params):
			res = {'hru_ps': 1.0, 'dp_ps': dp_ps, 'hru_es': 1.0, 'dp_es': dp_es,
				'k': 0.01, 'evap': 0.7, 'vol_area_co': 0, 'vol_dp_a': 0,
				'vol_dp_b': 0, 'hru_frac': 1.0}
			res.update(params)
			return res

		hru_wetland_dict={}
		#TODO wetland parameters per regionalization
		res_rel_id, winit_id, wnut_id, wsed_id = self.WetlandInitial()
		wetlandobjs = {}
		wetlandobjs_measures = {}
		wetland_lu = settings.WetlandsVars['WetlandLandUseIDs']
		cnt0 = 2 * len(self.watershed.catchments)
		cnt = cnt0
		dp_ps=settings.WetlandsVars['wet_normD'] * 1000 # m->mm
		dp_es = settings.WetlandsVars['wet_maxD'] * 1000  # m->mm
		wid = 1
		
		defaultmgtproj: management.Tcropmanagement = None

		LU2Wetland = getattr(self.watershed,"LU2Wetland", None)
		if LU2Wetland is not None:
				defaultmgtproj = getattr(self.watershed,"mgtproj", None)
				cnt += len(LU2Wetland)
				a = {}
				a.update( LU2Wetland)
				LU2Wetland = a
		else:
			LU2Wetland = None
		# === Pre-pass: select HRUs per groupcode based on application_fraction ===
		selected_hrus_for_wetland = None
		if LU2Wetland is not None:
			eligible_by_group = {}
			for cment in self.watershed.catchments:
				if not cment.hasHRUs(): continue
				for HRU in cment.HRUs:
					if HRU.landuse.code in wetland_lu: continue
					mgtproj_pre = defaultmgtproj if HRU.cropmanagement is None else HRU.cropmanagement
					if mgtproj_pre is None: continue
					mgtdata_pre = mgtproj_pre.data.get(HRU.landuse.code)
					if mgtdata_pre is None: continue
					gc_pre = mgtdata_pre.luclass.upper()
					if LU2Wetland.get(gc_pre) is None: continue
					if gc_pre not in eligible_by_group:
						eligible_by_group[gc_pre] = []
					eligible_by_group[gc_pre].append(HRU.HRUnumWatershed)
			selected_hrus_for_wetland = set()
			for gc, hruids in eligible_by_group.items():
				frac = LU2Wetland.get(gc, {}).get('application_fraction', 1.0)
				sorted_ids = sorted(hruids)
				if frac >= 1.0:
					n_sel = len(sorted_ids)
				elif frac <= 0.0:
					n_sel = 0
				else:
					n_sel = max(1, int(len(sorted_ids) * frac))
				selected_hrus_for_wetland.update(sorted_ids[:n_sel])
		# === End pre-pass ===
		for cment in self.watershed.catchments:
			if not cment.hasHRUs(): continue
			for HRU in cment.HRUs:
				hruid = HRU.HRUnumWatershed
				if HRU.landuse.code in wetland_lu:
					wobj = wetlandobjs.get(cment.localsubbasinnr, None)
					if wobj is None:
						hyd_wet = hyd_wet_default(id=wid, name=get_name('hydwet', cment.localsubbasinnr, cnt))
						wet = {
							'id': wid,
							'name': get_name('wet', cment.localsubbasinnr, cnt),
							'init': winit_id,
							'hyd': wid,
							'rel': res_rel_id,
							'sed': wsed_id,
							'nut': wnut_id
						}
						wobj=(wet, hyd_wet)
						wetlandobjs[cment.localsubbasinnr]=wobj
						wid=wid+1
					hru_wetland_dict[hruid] = wobj[0]['id']
				else:
					if LU2Wetland is None: continue
					if selected_hrus_for_wetland is not None and hruid not in selected_hrus_for_wetland:
						continue
					mgtproj = defaultmgtproj if HRU.cropmanagement is None else HRU.cropmanagement
					mgtdata = mgtproj.data[HRU.landuse.code]
					groupcode = mgtdata.luclass.upper()
					wetlandSett  = LU2Wetland.get(groupcode)
					if wetlandSett is None: continue
					wetland_key = hruid
					wobj = wetlandobjs.get(wetland_key, None)
					if wobj is None:
						hyd_wet = hyd_wet_default(id=wid, name=f'm_hydwet_{groupcode}_{hruid}')
						swat_sett = {k: v for k, v in wetlandSett.items() if k != 'application_fraction'}
						hyd_wet.update(swat_sett)
						wet = {
							'id': wid,
							'name': f'm_wet_{groupcode}_{hruid}',
							'init': winit_id,
							'hyd': wid,
							'rel': res_rel_id,
							'sed': wsed_id,
							'nut': wnut_id
						}
						wobj=(wet, hyd_wet)
						wetlandobjs[wetland_key] = wobj
						wid=wid+1
					hru_wetland_dict[hruid] = wobj[0]['id']


		if len(wetlandobjs)>0:
			[wetlands,hyd_wets] = list(zip(*wetlandobjs.values()))
			db_lib.bulk_insert(self.project_db, reservoir.Hydrology_wet, hyd_wets)
			db_lib.bulk_insert(self.project_db, reservoir.Wetland_wet, wetlands)
		return hru_wetland_dict

	def GetHRU_topo(self, hrudict):
		t1=time.time()
		topo_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']

			slp_len = get_slope_len(hru.slope)
			topo = {
				'name': get_name('topohru', hru.HRUnumWatershed, self.watershed.HRUcount),
				'slp': hru.slope / 100, 'slp_len': slp_len, 'lat_len': slp_len,
				'dist_cha': 121.0, 'depos': 0, 'type': 'hru'
			}

			topo_dict[hruid]=topo

		# CN changes due to calibration and regional parameters
		self.UpdateHRUCoefficient(hrudict, 'topography_hyd', topo_dict)

		# grouping for hru topo not necessary, 1 hru<-> 1 topo
		iddict = {}
		with self.project_db.atomic():
			for hruid, row in topo_dict.items():
				pi = hydrology.Topography_hyd.create(**dict(row))
				iddict[hruid] = pi.id
		print('TT:',time.time()-t1)
		return iddict

	def get_perco(self, soilz):
	# find percolation coefficient PERCO of SWAT+ from reverse engineering SWAT coefficient
		dep_imp = 3100
		xx = (dep_imp - soilz)/1000.0
		perco_coef = xx / (xx + np.exp(8.833 - 2.598 * xx)) # see SWAT v.627 percmicro.f , line 144
		perco = 0.000001 + np.exp(-np.exp(-(np.log(perco_coef) + 5.6862) / 1.0052)) #SWAT+ topohyd_init.f90, line 60
		return perco
	def GetHRU_hyd(self, hrudict):
		t1=time.time()
		hyd_dict={}
		for hruid, hruinfo in hrudict.items():
			hru = hruinfo['hru']
			soil = hruinfo['soil']
			perco = self.get_perco(soil['dp_tot'])
			# slope = hru.slope / 100
			# hyd_calc = hydrology.Hydrology_hyd.get_perco_cn3_swf_latq_co(soil['hyd_grp'], slope)
			hyd = {
				'id': hruid,
				'name': get_name('hyd', hru.HRUnumWatershed, self.watershed.HRUcount),
				'lat_ttime': 0.0, 'lat_sed': 0.00, 'can_max': 1.0, 'esco': 0.95,
				'epco': 1.00, 'orgn_enrich': 0.00, 'orgp_enrich': 0.00, 'cn3_swf': 0.0,
				'bio_mix': 0.20, 'perco': perco, 'lat_orgn': 0.00, 'lat_orgp': 0.00,
				'harg_pet': 0.00, 'latq_co': 1.0
			}

			hyd_dict[hruid]=hyd

		# CN changes due to calibration and regional parameters
		self.UpdateHRUCoefficient(hrudict, 'hydrology_hyd', hyd_dict)

		# grouping for hru topo not necessary, 1 hru<-> 1 topo
		iddict = {}
		with self.project_db.atomic():
			for hruid, row in hyd_dict.items():
				pi = hydrology.Hydrology_hyd.create(**dict(row))
				iddict[hruid] = pi.id
		print('TT:',time.time()-t1)
		return iddict

	def insert_hrus(self):
		"""
		Insert hru_data.hru SWAT+ data from GIS database.
		"""
		print('Getting HruDict')
		hrudict = self.HruDict()
		print('Getting HRU topography')
		topo_per_hru = self.GetHRU_topo(hrudict)
		print('Getting HRU hydrology')
		hyd_per_hru = self.GetHRU_hyd(hrudict)
		print('Getting landuse')
		lu_per_hru=self.GetHRU_landuse(hrudict)
		print('Getting wetland')
		wetland_per_hru = self.GetWetland()
		print('Getting hru soil parameters')
		soil_per_hru = self.GetHRUSoil(hrudict)
		print('Getting hru snow parameters')
		snow_per_hru = self.GetHRUSnow(hrudict)
		print('Getting hru field parameters')
		field_per_hru = self.GetHRUField()

		print('Inserting hrus')
		nutrients_dict={}

		## Create default nutrients.sol
		#nut = soils.Nutrients_sol.create(
		#	name='soilnut1',dp_co = 0.001,tot_n = 13.00,min_n = 6.00,
		#	org_n = 3.00,tot_p = 6.55,min_p = 3.50,org_p = 0.40,
		#	sol_p = 0.15,h3a_p = 0.25,mehl_p = 1.20,bray_p = 0.85
		#)

		#sp = init.Soil_plant_ini.create(
		#	name='soilplant1',
		#	sw_frac=0,
		#	nutrients=nut.id
		#)
		nut,sp = None, None
		hrus = []
		hru_cons = []
		elem_subs = []
		lsu_eles = []
		fields = []
		#bsn_area = gis.Gis_subbasins.select(fn.Sum(gis.Gis_subbasins.area)).scalar()
		#cnt = np.max([np.max([HRU.HRUnumWatershed for HRU in cment.HRUs]) for cment in self.watershed.catchments])
		cnt = self.watershed.HRUcount
		#cnt = 10000 #get_max_id(gis.Gis_hrus)
		topo_id0 = hydrology.Topography_hyd.select().count()
		topo_count=topo_id0+cnt
		#i = 1
		wi = 1
		watershed_area=np.sum([cment.area+cment.externalarea for cment in self.watershed.catchments])
		for cment in self.watershed.catchments:
			if not cment.hasHRUs(): continue
			cmentArea = cment.area+cment.externalarea
			cmnetAreaExtFr = 1+cment.externalarea/cment.area
			for HRU in cment.HRUs:
				# print(f"Checking HRU Soil - ID: {HRU.soil.id}, Code: {HRU.soil.code}")
				# nutsp = nutrients_dict.get(HRU.soil.id)
				nutsp = nutrients_dict.get(HRU.soil.code)
				if nutsp is None:
					# print(f"  --> [WRITE] Attempting to insert database record for: soilnut_{HRU.soil.code}")
					nutspid = len(nutrients_dict)+1
					if config.SelectedSWATVersion.PAIC<2:
						nut = soils.Nutrients_sol.create(
							name=f'soilnut_{HRU.soil.code}',
							dp_co = 0.001,		tot_n = 7.00, 		min_n = 3.00,
							org_n = 1.00,		tot_p = 2.55,		min_p = 0.50,
							org_p = 0.20,		sol_p = 0.15,		h3a_p = 0.25,
							mehl_p = 1.20,		bray_p = 0.85
						)
					if config.SelectedSWATVersion.PAIC<7:
						# SWAT + EDITOR 2.0.4
						# temporary nutrients.sol according to SWAT+ 60.5.4, meanings of variables incorrect, ordering correct
						nut = soils.Nutrients_sol.create(
							name=f'soilnut_{HRU.soil.code}',
							dp_co = 0.001,		tot_n = 5.00 , 		min_n = 7.00, # exp_co, sol_p, nitrate
							org_n = 0.02,		tot_p = 10.0,		min_p = 80,   # fracthumact, hum_c_n, hum_c_p
							org_p = 3.5,		sol_p = 0.15,		h3a_p = 0.25, # inorgP, watersol_P, h3a_p
							mehl_p = 1.20,		bray_p = 0.85  # mehl_p, bray_p
						)
					else:
						nut = soils.Nutrients_sol.create(
							name = f'soilnut_{HRU.soil.code}',
							exp_co = 0.001,		lab_p = 5.0,		nitrate = 7.00,
							fr_hum_act = 0.02,	hum_c_n = 10.0,		hum_c_p = 80.0,
							inorgp = 3.5,		watersol_p = 0.15,	h3a_p = 0.25,
							mehlich_p = 1.20,	bray_strong_p = 0.85
							)

					sp = init.Soil_plant_ini.create(
						name=f'soilplant_{HRU.soil.code}',
						sw_frac=0,
						nutrients=nut.id
					)
					# nutrients_dict[HRU.soil.id] = (nut,sp)
					nutrients_dict[HRU.soil.code] = (nut, sp)
				else:
					nut,sp = nutsp
				hruid = HRU.HRUnumWatershed #HRUnumSubbasin
				#if hruid in hruidset:
				#	print("problema!")
				#hruidset.add(hruid)
				hru_name = get_name('hru', hruid, cnt)
				topo_id = topo_id0+hruid
				#soil = soils.Soils_sol.get_or_none(soils.Soils_sol.name == HRU.soil.code)
				#soil = soils.Soils_sol.get_or_none(soils.Soils_sol.name == row.soil)
				#if soil is None:
				#	raise ValueError('Soil "{s}" does not exist in your soils_sol table. Check your project in GIS and make '
				#					 'sure all soils from the gis_hrus table exist in soils_sol.'.format(s=HRU.soil.code))
				soil = soil_per_hru.get(hruid)
				# landuse for the hru
				#lum_dict.get(lowercase_landuse, None),
				field_id = field_per_hru.get(hruid)

				hru_data = {
					'id': hruid,
					'name': hru_name,
					'topo': topo_per_hru.get(hruid),
					'hydro': hyd_per_hru.get(hruid),
					'lu_mgt': lu_per_hru.get(hruid),
					'soil_plant_init': sp.id,
					'snow': snow_per_hru.get(hruid),
					'surf_stor': wetland_per_hru.get(hruid, None),
					'soil': soil.id,
					'field': field_id #cment.swat.rtu_id
				}

				hrus.append(hru_data)
				#topo_id += 1
				lat,lon,elev = cment.centroidLonLat[1], cment.centroidLonLat[0], cment.elevation
				con = {
					'id': hruid,
					'hru': hruid,
					'name': hru_name,
					'gis_id': cment.id,
					'elev': elev,
					'lat': lat,
					'lon': lon,
					'area': HRU.effective_area/10000*cmnetAreaExtFr,
					'ovfl': 0,
					'rule': 0
				}
				hru_cons.append(con)

				elem_sub = {
					'id': hruid,
					'name': hru_name,
					'rtu': cment.swat.rtu_id,
					'obj_typ': 'hru',
					'obj_id': hruid,
					'frac': HRU.effective_area / cment.area
				}
				elem_subs.append(elem_sub)

				lsu_ele = {
					'id': hruid,
					'name': hru_name,
					'obj_typ': 'hru',
					'obj_typ_no': hruid,
					'bsn_frac': HRU.effective_area*cmnetAreaExtFr / watershed_area,
					'sub_frac': HRU.effective_area / cment.area,
					'reg_frac': HRU.effective_area / cment.area,
					'ls_unit_def': cment.swat.rtu_id
				}
				lsu_eles.append(lsu_ele)
				##i += 1
		#db_lib.bulk_insert(self.project_db, hydrology.Hydrology_hyd, hyds)
		#db_lib.bulk_insert(self.project_db, hydrology.Topography_hyd, topos)
		db_lib.bulk_insert(self.project_db, hru.Hru_data_hru, hrus)
		db_lib.bulk_insert(self.project_db, connect.Hru_con, hru_cons)
		if self.useRoutingUnits:
			db_lib.bulk_insert(self.project_db, connect.Rout_unit_ele, elem_subs)
		db_lib.bulk_insert(self.project_db, regions.Ls_unit_ele, lsu_eles)

	def insert_recall(self):
		"""
		Insert recall (point source) SWAT+ tables from GIS database.
		"""
		self.updateMonthlyPointSources_recall()

	def FillSolParameters(self):
		#map swat2012 to swat+
		Soils_sol_map=(
			("id",None),("nlayers",None),("snam","name"),
			("hydgrp","hyd_grp"),("anion_excl","anion_excl"),("sol_zmx","dp_tot"),
			("sol_crk","perc_crk"),("texture","texture"),
			(None,"description"))
		Soils_sol_layer_map=(
			("","layer_num"),("sol_bd","bd"),
			("sol_z","dp"),("sol_awc","awc"),("sol_cbn","carbon"),
			("sol_k","soil_k"),("clay","clay"),("sand","sand"),
			("silt","silt"),("rock","rock"),("sol_alb","alb"),
			("sol_ec","ec"),("usle_k","usle_k"),("sol_ph","ph"),
			("sol_cal","caco3"),("sol_orgp","p_org"),("sol_labp","labp"),
			("sol_orgn","n_org"),("sol_no3","no3"))
		defaultSoilParams = {#'oid':	1,'subbasin':	1,'hru':	1,'landuse':	'UTRN',
'soil':	'FARMINGTON',
'slope_cd':	'0-9999',
'snam':	'FARMINGTON',
'nlayers':	3,
'hydgrp':	'C',
'sol_zmx':	482.600006103516,
'anion_excl':	0.5,
'sol_crk':	0.5,
'texture':	'L-L-UWB',
'sol_z1':	203.2,
'sol_bd1':	1.25,'sol_awc1':	0.16,'sol_k1':	33,'sol_cbn1':	2.33,'clay1':	18.5,'silt1':	38.54,
'sand1':	42.96,'rock1':	10.29,'sol_alb1':	0.01,'usle_k1':	0.32,'sol_ec1':	0,
"sol_orgp1":0.0, "sol_orgn1":0.0, "sol_labp1":0.0, "sol_no31":0.0,
'sol_z2':457.2,
'sol_bd2':	1.35,'sol_awc2':0.13,'sol_k2':23,'sol_cbn2':0.78,'clay2':18.5,'silt2':38.54,
'sand2':42.96,'rock2':17.44,'sol_alb2':0.05,'usle_k2':0.32,'sol_ec2':0,
"sol_orgp2":0.0, "sol_orgn2":0.0, "sol_labp2":0.0, "sol_no32":0.0,
'sol_z3':	482.6,
'sol_bd3':	2.5,'sol_awc3':	0.01,'sol_k3':	600,'sol_cbn3':	0.26,'clay3':	5,'silt3':	25,
'sand3':	70,'rock3':	98,'sol_alb3':	0.14,'usle_k3':	0,'sol_ec3':	0,
"sol_orgp3":0.0, "sol_orgn3":0.0, "sol_labp3":0.0, "sol_no33":0.0,
'sol_z4':	0,
'sol_bd4':	0,'sol_awc4':	0,'sol_k4':	0,'sol_cbn4':	0,'clay4':	0,'silt4':	0,
'sand4':	0,'rock4':	0,'sol_alb4':	0,'usle_k4':	0,'sol_ec4':	0,
"sol_orgp4":0.0, "sol_orgn4":0.0, "sol_labp4":0.0, "sol_no34":0.0,
'sol_z5':	0,
'sol_bd5':	0,'sol_awc5':	0,'sol_k5':	0,'sol_cbn5':	0,'clay5':	0,'silt5':	0,
'sand5':	0,'rock5':	0,'sol_alb5':	0,'usle_k5':	0,'sol_ec5':	0,
"sol_orgp5":0.0, "sol_orgn5":0.0, "sol_labp5":0.0, "sol_no35":0.0,
'sol_z6':	0,
'sol_bd6':	0,'sol_awc6':	0,'sol_k6':	0,'sol_cbn6':	0,'clay6':	0,'silt6':	0,
'sand6':	0,'rock6':	0,'sol_alb6':	0,'usle_k6':	0,'sol_ec6':	0,
"sol_orgp6":0.0, "sol_orgn6":0.0, "sol_labp6":0.0, "sol_no36":0.0,
'sol_z7':	0,
'sol_bd7':	0,'sol_awc7':	0,'sol_k7':	0,'sol_cbn7':	0,'clay7':	0,'silt7':	0,
'sand7':	0,'rock7':	0,'sol_alb7':	0,'usle_k7':	0,'sol_ec7':	0,
"sol_orgp7":0.0, "sol_orgn7":0.0, "sol_labp7":0.0, "sol_no37":0.0,
'sol_z8':	0,
'sol_bd8':	0,'sol_awc8':	0,'sol_k8':	0,'sol_cbn8':	0,'clay8':	0,'silt8':	0,
'sand8':	0,'rock8':	0,'sol_alb8':	0,'usle_k8':	0,'sol_ec8':	0,
"sol_orgp8":0.0, "sol_orgn8":0.0, "sol_labp8":0.0, "sol_no38":0.0,
'sol_z9':	0,
'sol_bd9':	0,'sol_awc9':	0,'sol_k9':	0,'sol_cbn9':	0,'clay9':	0,'silt9':	0,
'sand9':	0,'rock9':	0,'sol_alb9':	0,'usle_k9':	0,'sol_ec9':	0,
"sol_orgp9":0.0, "sol_orgn9":0.0, "sol_labp9":0.0, "sol_no39":0.0,
'sol_z10':	0,
'sol_bd10':	0,'sol_awc10':0,'sol_k10':	0,'sol_cbn10':0,'clay10':	0,'silt10':	0,
'sand10':	0,'rock10':	0,'sol_alb10':0,'usle_k10':0,'sol_ec10':0,
"sol_orgp10":0.0, "sol_orgn10":0.0, "sol_labp10":0.0, "sol_no310":0.0,
'sol_cal1':0,'sol_cal2':0,'sol_cal3':0,'sol_cal4':0,'sol_cal5':0,'sol_cal6':0,'sol_cal7':0,'sol_cal8':0,'sol_cal9':0,'sol_cal10':0,
'sol_ph1':0,'sol_ph2':0,'sol_ph3':0,'sol_ph4':0,'sol_ph5':0,'sol_ph6':0,'sol_ph7':0,'sol_ph8':0,'sol_ph9':0,'sol_ph10':0}

		usedsoils = {}
		for cment in self.watershed.catchments:
			for HRU in cment.HRUs:
				usedsoils[HRU.soil.id]=HRU.soil.code
		if len(usedsoils)==0: # no HRU in catchment
			return
		engine= settings.pg_engine()
		sqltxt="SELECT * FROM {tbl} WHERE snam in ({codelist})".format(
			tbl=PG_helper.getCompleteTableName(settings.SWAT2012DB.USERSOIL_TABLE),
			#fieldlist=','.join("cpnm", "cropname"),
			codelist = ','.join(["'{0}'".format(i)for i in usedsoils.values()])
			)
		ssm = dict([(i[1],i[0]) for i in Soils_sol_map if i[1] is not None])
		sslm = dict([(i[1],i[0]) for i in Soils_sol_layer_map if i[1] is not None])
		with engine.connect() as con:
			rs = con.execute(sqltxt)
			for r in rs:
				data_sol = {}
				for k,v in ssm.items():
					if r.has_key(v):
						sp = r[v]
					else:
						sp = defaultSoilParams.get(v)
					data_sol[k] = sp
				soil = (soils.Soils_sol.insert(data_sol).execute())
				for i in range(int(r["nlayers"])):
					data_sol_layer = {}
					for k,v in sslm.items():
						kk = "{0}{1}".format(v,i+1)
						if r.has_key(kk):
							spl = r[kk]
						else:
							spl = defaultSoilParams.get(kk)
						data_sol_layer[k] = spl
					data_sol_layer["layer_num"] = i+1
					data_sol_layer["soil"] = soil#query = soils.Soils_sol.select().where(soils.Soils_sol.id = soil)
					soil_layer = (soils.Soils_sol_layer.insert(data_sol_layer).execute())

	def insert_hru_conn(self):
		conn_list=[]
		id=1
		for cment in self.watershed.catchments:
			con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
			for HRU in cment.HRUs:
				hruid = HRU.HRUnumWatershed
				if con is not None:
					conn_list.append({
							'hru_con': hruid,
							'order': 1,
							'obj_typ': con[0].value,
							'obj_id': con[1],
							'hyd_typ': "tot", 'frac': 1.0
						})
					conn_list.append({
							'hru_con': hruid,
							'order': 1,
							'obj_typ': "aqu",
							'obj_id': cment.swat.aquifer_id,
							'hyd_typ': "rhg", 'frac': 1.0
						})
		db_lib.bulk_insert(self.project_db, connect.Hru_con_out, conn_list)

	def insert_rtu_conn(self):
		conn_list=[]
		id=1
		for cment in self.watershed.catchments:
			if cment.swat.rtu_id is None: continue
			con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
			if con is not None:
				conn_list.append({
						'rtu_con': cment.swat.rtu_id,
						'order': 1,
						'obj_typ': con[0].value,
						'obj_id': con[1],
						'hyd_typ': "tot", 'frac': 1.0
					})
				conn_list.append({
						'rtu_con': cment.swat.rtu_id,
						'order': 1,
						'obj_typ': "aqu",
						'obj_id': cment.swat.aquifer_id,
						'hyd_typ': "rhg", 'frac': 1.0
					})
		db_lib.bulk_insert(self.project_db, connect.Rout_unit_con_out, conn_list)

	def insert_aqu_conn(self):
		conn_list=[]
		for cment in self.watershed.catchments:
			if cment.swat.aquifer_id is not None:
				con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.aqu)
				if con is not None:
					conn_list.append({
							'aquifer_con': cment.swat.aquifer_id,
							'order': 1,
							'obj_typ': con[0].value,
							'obj_id': con[1],
							'hyd_typ': "tot", 'frac': 1.0
						})
				conn_list.append({
						'aquifer_con': cment.swat.aquifer_id,
						'order': 2,
						'obj_typ': "aqu",
						'obj_id': self.deep_aquifers_id,
						'hyd_typ': "rhg", 'frac': 1.0
					})
				
		db_lib.bulk_insert(self.project_db, connect.Aquifer_con_out, conn_list)


	def insert_channel_conn(self):
		orders={}
		for cment in self.watershed.catchments:
			id = int(cment.segment.id)
			orders[id] = 1
		for cment in self.watershed.catchments:
			if cment.segment.segmentTo is not None:
				id = int(cment.segment.segmentTo.id)
				if id in orders:
					orders[id] += 1
		conn_list=[]
		#'code': 'tot', 'description': 'total flow'},
					#'code': 'rhg', 'description': 'recharge'},
					#'code': 'sur', 'description': 'surface'},
					#'code': 'lat', 'description': 'lateral'},
					#'code': 'til','description': 'tile'
		for cment in self.watershed.catchments:
			if cment.swat.channel_id is not None:
				con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.sdc)
				if con is not None:
					conn_list.append({'chandeg_con': cment.swat.channel_id, 'order': 1,'obj_typ': con[0].value,
									'obj_id': con[1],
									'hyd_typ': "tot", 'frac': 1.0
								})
				else:
					# sink
					pass
		db_lib.bulk_insert(self.project_db, connect.Chandeg_con_out, conn_list)

	def insert_reservoir_conn(self):
		res_con_outs = []
		for cment in self.watershed.catchments:
			if cment.swat.reserv_id is not None:
				con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.res)
				if con is not None:
					res_con_outs.append({'reservoir_con': cment.swat.reserv_id, 'order': 1,
											'obj_typ': con[0].value,'obj_id': con[1],
											'hyd_typ': "tot", 'frac': 1.0
								})
				

		#res_con_outs = self.get_connections([RouteCat.WTR, RouteCat.PND, RouteCat.RES], 'reservoir_con', self.gis_to_res_ids)
		db_lib.bulk_insert(self.project_db, connect.Reservoir_con_out, res_con_outs)

	def insert_transfer_conn(self):
		res_con_outs = []
		chann_con_outs = []
		for cment in self.watershed.catchments:
			inlets = dict()
			for tr in cment.segment.transfersfrom:
				for outls in tr.outletFrom.segments:
					ocment = outls.catchment
					if ocment.watershed==cment.watershed:
						inlets[ocment]=tr.multiplier
			if len(inlets)>0:
				con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
				if con is not None:
					for inl,mult in inlets.items():
						conFrom = CatchmentSetup.getWatersheadOutflow(inl)
						if conFrom is not None:
							pass
							#res_con_outs.append({'reservoir_con': cment.swat.reserv_id, 'order': 1,
							#				'obj_typ': con[0].value,'obj_id': con[1],
							#				'hyd_typ': "tot", 'frac': 1.0
							#	})
		db_lib.bulk_insert(self.project_db, connect.Reservoir_con_out, res_con_outs)
		db_lib.bulk_insert(self.project_db, connect.Chandeg_con_out, chann_con_outs)

	def insert_connections(self):
		#cats_to_obj_typ = {
		#	RouteCat.CH: 'sdc',		RouteCat.AQU: 'aqu',	RouteCat.DAQ: 'aqu',	RouteCat.LSU: 'ru',
		#	RouteCat.WTR: 'res',	RouteCat.RES: 'res',	RouteCat.PND: 'res'	}
		#HRU -> RTU -> Cannel
		#			-> Aqu
		if self.useRoutingUnits:
			self.insert_rtu_conn()
		else:
			self.insert_hru_conn()
		self.insert_channel_conn()
		self.insert_aqu_conn()
		self.insert_reservoir_conn()
		self.insert_transfer_conn()

		#res_con_outs = self.get_connections([RouteCat.WTR, RouteCat.PND, RouteCat.RES], 'reservoir_con', self.gis_to_res_ids)
		#db_lib.bulk_insert(self.project_db, connect.Reservoir_con_out, res_con_outs)

	def insert_lsus(self):
		if connect.Hru_con.select().count() > 0:
			lsu_eles = []
			lsu_defs = []
			from peewee import fn
			bsn_area = connect.Hru_con.select(fn.Sum(connect.Hru_con.area)).scalar()
			if bsn_area <= 0:
				raise ValueError('Project watershed area cannot be zero. Error summing HRU areas.')
			lsu_count = len(self.watershed.catchments)
			for cment in self.watershed.catchments:
				name = get_name('lsu', cment.localsubbasinnr, lsu_count)
				area =  (cment.area+cment.externalarea)/10000
				lsu_def = {
					'id': cment.localsubbasinnr,
					'name': name,
					'area': area
				}
				lsu_defs.append(lsu_def)
			# for row in connect.Rout_unit_con.select().order_by(connect.Rout_unit_con.id):
			# 	if connect.Rout_unit_ele.select().where(connect.Rout_unit_ele.rtu_id == row.rtu.id).count() > 0:
			# 		lsu_def = {
			# 			'id': row.rtu.id,
			# 			'name': row.name,
			# 			'area': row.area
			# 		}
			# 		lsu_defs.append(lsu_def)
			db_lib.bulk_insert(self.project_db, regions.Ls_unit_def, lsu_defs)

	def SetAquiferNutrients(self, aqudict):
		#TODO in previous project initial nutrients in aquifers were HRU dependent - should we do it now as well??
		# Weighted average (by landuse group area) of initial nutrient concentrations
		mgtproj = self.watershed.project.mgtproj  ## management project object
		for cment in self.watershed.catchments:
			totarea = 0.0
			totno3 = 0.0
			totsolp = 0.0
			for hru in cment.HRUs:
				if hru.landuse.code in mgtproj.data:
					mgtdata = mgtproj.data[hru.landuse.code]
					groupcode = mgtdata.luclass.upper()
					totarea = totarea + hru.effective_area
					if groupcode in settings.GW_ConcN:
						totno3 = totno3 +settings.GW_ConcN[groupcode]*hru.effective_area  ## initial concentration of nitrate in shallow aquifer
					if groupcode in settings.GW_ConcP:
						totsolp = totsolp+settings.GW_ConcP[groupcode]*hru.effective_area  ## initial concentration of solp in shallow aquifer
			if totarea>0.0:
				values = aqudict[cment.localsubbasinnr]
				values['sol_p']=totsolp/totarea
				values['no3_n']=totno3/totarea


	def UpdateAquiferCoefficients(self, aqudict, table):
		for cment in self.watershed.catchments:
			if cment.hasHRUs():
				values = aqudict[cment.localsubbasinnr]
				dfc = cment.coefficients
				if dfc is not None:
					dfc = dfc[dfc['table'] == table]
					for r in dfc.itertuples(index=False):
						self.UpdateCoefficient(values, r.coefficient, r.type, r.value)


	def insert_aquifers(self):
		#cnt = np.max([int(cment.id) for cment in self.watershed.catchments])+1
		cnt = len(self.watershed.catchments)
		deep_aquifers_count = 1#get_max_id(gis.Gis_deep_aquifers)
		aqu_count = cnt + deep_aquifers_count
		if aquifer.Aquifer_aqu.select().count() == 0:
			init_aqu = None
			aquifer_aqus = {}
			aquifer_cons = []
			lon,lat,area,elev = 0.0,0.0,0.0,0.0
			id=1
			for cment in self.watershed.catchments:
				#self.gis_to_aqu_ids[row.id] = i
				#id = int(cment.id)
				cmentArea = cment.area + cment.externalarea
				if not cment.hasHRUs():continue
				if id==1:
					init_aqu = aquifer.Initial_aqu.create( name='initaqu1', org_min=1)
				aqu_name = get_name('aqu', cment.localsubbasinnr, aqu_count)
				aquifer_aqus[cment.localsubbasinnr]=aquifer.Aquifer_aqu.get_default_shallow(id, aqu_name, init_aqu.id)
				aqu_con = {
					'aqu': id,
					'id': id,
					'name': aqu_name,
					'gis_id': id,
					'lat': cment.centroidLonLat[1],
					'lon': cment.centroidLonLat[0],
					'area': cmentArea/10000,
					'elev': cment.elevation,
					'ovfl': 0,
					'rule': 0
				}
				lon+=cment.centroidLonLat[0]
				lat+=cment.centroidLonLat[0]
				area += cmentArea
				elev += cment.elevation*cmentArea
				aquifer_cons.append(aqu_con)
				cment.swat.aquifer_id = id
				id+=1
			#TODO initial nutrients in groundwater
			self.SetAquiferNutrients(aquifer_aqus)
			self.UpdateAquiferCoefficients(aquifer_aqus, 'aquifer_aqu')
			lon,lat = lon/len(self.watershed.catchments),lat/len(self.watershed.catchments)
			if id>1:
				aqu_name = get_name('aqu_deep', id, aqu_count)
				aquifer_aqus[-1]=aquifer.Aquifer_aqu.get_default_deep(id, aqu_name, init_aqu.id)
				aqu_con = {
					'aqu': id,
					'id': id,
					'name': aqu_name,
					'gis_id': id,
					'lat': lat,
					'lon': lon,
					'area': area/10000,
					'elev': elev/area-10,
					'ovfl': 0,
					'rule': 0
				}
				aquifer_cons.append(aqu_con)
				self.deep_aquifers_id = id
			db_lib.bulk_insert(self.project_db, aquifer.Aquifer_aqu, list(aquifer_aqus.values()))
			db_lib.bulk_insert(self.project_db, connect.Aquifer_con, aquifer_cons)
	def PreprocessOperations(self, lucode, operations):
		#print('Preprocess operations0', lucode, operations)
		processed = {}
		for opnpk in sorted(operations):
			processed[opnpk] = copy.deepcopy(operations[opnpk])
			op = operations[opnpk]
			value_string = op[4] if len(op) > 4 else None
			value_string = value_string if value_string != "" else None
			if (op[0] == "P"):
				# set plantcode
				plantcode = lucode if value_string is None else value_string
				hu = op[2]
				plantname = self.plants_heatunits.get((plantcode, hu))
				if len(op)<5:
					op = [op[0],op[1],op[2],op[3],None]
				processed[opnpk][4] = plantname if plantname is not None else plantcode
		#print('Preprocess operations1', processed)
		# get which plant at harvest&kill and harvest only operations
		sorted_npk = list(sorted(processed))
		currentplant = None
		for i in range(len(sorted_npk)):
			opnpk = sorted_npk[i]
			op = processed[opnpk]
			if (op[0] == "P"):
				currentplant = op[4]
			elif (op[0]=="H") or (op[0]=="K"):
				processed[opnpk][2] = currentplant
				currentplant = None
			elif (op[0]=="Mowing")  or (op[0]=="HO"):
				processed[opnpk][2] = currentplant
		if currentplant is not None: # autumn plant
			for i in range(len(sorted_npk)):
				opnpk = sorted_npk[i]
				op = operations[opnpk]
				if (op[0] == "H") or (op[0]=="K"):
					processed[opnpk][2] = currentplant
					break
				elif (op[0]=="Mowing")  or (op[0]=="HO"):
					processed[opnpk][2] = currentplant
		#print('Preprocess operations2', processed)
		return processed

	def GetPlantedPlants(self, lucode, operations):
		result = []
		for opnpk, op in operations.items():
			# check plant operation PHUs
			if op[0] == "P":
				# phu = np.round(op[2],2)
				phu = op[2]
				value_string = op[4] if len(op) > 4 else None
				plantcode = lucode if value_string is None or value_string == "" else value_string
				# print(lucode, plantcode, ':::', phu, opnpk, op)
				result.append((plantcode, phu))
		return result

	def UpdateForestPlantParameters(self):
		plantcodes = hru_parm_db.Plants_plt.select(hru_parm_db.Plants_plt.name)
		for plant in plantcodes:
			plantcode = plant.name
			if plantcode in self.watershed.project.mgtproj.data:
				mgtdata = self.watershed.project.mgtproj.data[plantcode]

				groupcode = mgtdata.luclass.upper()
				# bm_dieoff for forests
				if groupcode == settings.groupCodeForest:
					#baseplant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == plantcode)
					#data = model_to_dict(baseplant)
					hru_parm_db.Plants_plt.update(bm_dieoff=settings.management_vars["leaf_frac_veg_forest"]).where(hru_parm_db.Plants_plt.name == plantcode).execute()
				if groupcode == settings.groupCodePasture:
					#baseplant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == plantcode)
					#data = model_to_dict(baseplant)
					hru_parm_db.Plants_plt.update(bm_dieoff=settings.management_vars["leaf_frac_veg_pasture"]).where(hru_parm_db.Plants_plt.name == plantcode).execute()

	def PreparePlantHeatUnits(self):
		# make corrections for plant heat units from cropmanagement and alternative management tables
		lucodes_plants = {}
		for mgtproj in [self.watershed.project.mgtproj]+list(self.watershed.project.alternative_managements.values()):
			for lucode, mgtdata in mgtproj.data.items():
				if lucode not in lucodes_plants:
					lucodes_plants[lucode] = {}
				plantcodes = self.GetPlantedPlants(lucode, mgtdata.operations)
				for plantcode, phu in plantcodes:
					if plantcode not in lucodes_plants[lucode]:
						lucodes_plants[lucode][plantcode] = set()
					lucodes_plants[lucode][plantcode].add(phu)
		self.lucodes_plants = lucodes_plants

		plants_heatunits = {}
		for pu in lucodes_plants.values():
			for plantcode, hu_list in pu.items():
				if plantcode not in plants_heatunits:
					plants_heatunits[plantcode] = {}
				for hu in hu_list:
					plants_heatunits[plantcode][hu] =  None

		for plantcode, hu_dict in plants_heatunits.items():
			baseplant = None
			num = 1
			for hu in hu_dict:
				if baseplant is None:
					baseplant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == plantcode)
					if baseplant is None:
						break #lucode not in plant database
					plant = baseplant
				else:
					plant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == plantcode and
												   hru_parm_db.Plants_plt.days_mat == -hu)
				#print(plantcode, hu, plant)
				if plant is None:
					#baseplant.id = None
					num = num + 1
					data = model_to_dict(baseplant)
					data["id"] = None
					data["name"] = f"{plantcode}_V{num}"
					data["days_mat"] = -hu
					hu_dict[hu] = data["name"]
					hru_parm_db.Plants_plt.insert(**data).execute()
				else:
					hu_dict[hu] = f"{plantcode}_V{num}"  if num>1 else f"{plantcode}"
					hru_parm_db.Plants_plt.update(days_mat = -hu, name = hu_dict[hu]).where(hru_parm_db.Plants_plt.id==plant.id).execute()
		self.plants_heatunits = {}
		for plantcode, hu_dict in plants_heatunits.items():
			for hu, name in hu_dict.items():
				self.plants_heatunits[(plantcode, hu)] = name
		print('Plant/HU dist:', plants_heatunits )

	def InsertMeasuresAdditionalPlants(self):
		df_additional = getattr(self.watershed.project, "additionalplants", None)
		if df_additional is not None:
			fields = [i for i in hru_parm_db.Plants_plt._meta.fields.keys()]
			plantcodeset = set()
			for mgtproj in list(self.watershed.project.alternative_managements.values()):
				for lucode, mgtdata in mgtproj.data.items():
					plantcodes = self.GetPlantedPlants(lucode, mgtdata.operations)
					for plantcode, _ in plantcodes:
						plantcodeset.add(plantcode)
			for plantcode in plantcodeset:
				r = df_additional.loc[df_additional['name'] == plantcode]
				if len(r)>0:
					r = r.iloc[0]
					r = r.to_dict()
					print('Additional plant:', plantcode)
					data = {k: v for k, v in r.items() if k in fields}
					existingplant = hru_parm_db.Plants_plt.get_or_none(hru_parm_db.Plants_plt.name == plantcode)
					data["aeration"] = 0.0
					if existingplant is not None: #substitute plant parameters
						data['id'] = existingplant.id
						hru_parm_db.Plants_plt.update(**data).where(hru_parm_db.Plants_plt.id==existingplant.id).execute()
					else: # create new plant
						data['id'] = None
						hru_parm_db.Plants_plt.insert(**data).execute()

	def insert_plants_urban(self):
		engine= settings.pg_engine()

		for dbobj, tabledef in [(hru_parm_db.Plants_plt, settings.ManagementTables.PLANT_TABLE),
				  (hru_parm_db.Urban_urb, settings.ManagementTables.URBAN_TABLE),
				  (lum.Cntable_lum, settings.ManagementTables.CN_TABLE)
								]:

			sqltxt="SELECT * FROM {tbl}".format(
				tbl=PG_helper.getCompleteTableName(tabledef)
				)
			df = pd.read_sql(sqltxt, engine)
			dbobj.delete().execute()
			fields = [i for i in dbobj._meta.fields.keys()]
			data_list=[]
			for r in df.itertuples(index=False):
				r=r._asdict()
				data = {k:v for k,v in r.items() if k in fields}
				# TODO check all necessary fields exist
				## NEWERROR  Plants_plt  aeration
				if "aeration" in fields: data["aeration"] = 0.0
				data_list.append(data)
			db_lib.bulk_insert(self.project_db, dbobj, data_list)

		# insert predefined fertilizers
		for fertname, fertdata in settings.fertilizers.items():
			x=fertdata
			x['name']=fertname
			entity = hru_parm_db.Fertilizer_frt.get_or_none(name=fertname)
			if entity is not None:
				entity.delete_instance()
			hru_parm_db.Fertilizer_frt.create(**x)
		# insert predefined tillages
		for tillname, tilldata in settings.tillages.items():
			x=tilldata
			x['name']=tillname
			entity=hru_parm_db.Tillage_til.get_or_none(name=tillname)
			if entity is not None:
				entity.delete_instance()
			hru_parm_db.Tillage_til.create(**x)
		# insert predefined harvest operations
		for opname, op in settings.harvestoperations.items():
			x=op
			x['name']=opname
			entity=ops.Harv_ops.get_or_none(name=opname)
			if entity is not None:
				entity.delete_instance()
			ops.Harv_ops.create(**x)

		self.InsertMeasuresAdditionalPlants()
		self.PreparePlantHeatUnits()
		self.UpdateForestPlantParameters()

		for mgtproj in [self.watershed.project.mgtproj]+list(self.watershed.project.alternative_managements.values()):
			for lucode, mgtdata in mgtproj.data.items():
				mgtproj.data[lucode].operations = self.PreprocessOperations(lucode, mgtdata.operations)

	def updateOpsDb(self):
		# harvest efficiency for pastures
		ops.Harv_ops.update(harv_eff=settings.management_vars["harveff_pasture"]).where(ops.Harv_ops.name == settings.management_vars["mowingopname"]).execute()


	def SetSWATDBTables(self):
		self.insert_plants_urban()
		self.updateOpsDb()

	def Recall_dat_fieldAndDefault(self):
		recall_fields = set(list(recall.Recall_dat._meta.fields.keys())).difference(set(["id"]))
		default_recall_row_data = dict(zip(recall_fields,[0]*len(recall_fields)))
		default_recall_row_data.update({"jday":1, "day_mo":1})
		return recall_fields, default_recall_row_data

	def updateMonthlyPointSources_recall(self):
		print("Updating point sources")
		startTSID=37
		endTSID=72
		psobs=self.watershed.project.pointsources
		## prepare yearly "small" poitnsource loadings for each catchment	
	
		## start and end years of simulation
		startyear = settings.SimulationPeriod["IYR"]
		yearcount = settings.SimulationPeriod["NBYR"]
		# substance types 37,39,41,43,45,47,49,51,53,55,57,59,61,63, 65, 67, 69, 71 as defined in TSType table in mdb file for monthly records	
		engine = settings.pg_engine()
		#recall_fields = set(list(recall.Recall_dat._meta.fields.keys())).difference(set(["id"]))
		#default_recall_row_data = dict(zip(recall_fields,[0]*len(recall_fields)))
		recall_fields, default_recall_row_data = self.Recall_dat_fieldAndDefault()
		#if "sag" in recall_fields "sag" else "sm_agg"
		#if "lag" in recall_fields "lag" else "lg_agg"
		#for compatibility with older swat+ editor
		fmap={37:"flo",39:"sed",
			41: "orgn" if "orgn" in recall_fields else "ptl_n",
			43: "sedp" if "sedp" in recall_fields else "ptl_p",
			45: "no3" if "no3" in recall_fields else "no3_n",
			47: "nh3" if "nh3" in recall_fields else "nh3_n",
			49: "no2" if "no2" in recall_fields else "no2_n",
			51: "solp" if "solp" in recall_fields else "sol_p",
			53: "cbod" if "cbod" in recall_fields else "cbn_bod",
			55: "dox" if "dox" in recall_fields else "oxy",
			57:"chla"}#,59:"", 61:"", 63:"", 65:"", 67:"", 69:"", 71:""}
		#59Soluble Pesticide loading for the month (SWAT: SOLPSTMON)
		#61Sorbed Pesticide loading for the month (SWAT: SORBPSTMON)
		#63Loading of persistent bacteria for the month (SWAT: BACTPMON)
		#65Loading of less persistent bacteria for the month (SWAT: BACTLPMON)
		#67Loading of conservative metal #1 for the month (SWAT: CMTL1MON)
		#69Loading of conservative metal #2 for the month (SWAT: CMTL2MON)
		#71Loading of conservative metal #3 for the month (SWAT: CMTL3MON)
		
		rec_cons,rec_con_outs,recs,rec_data = [],[],[],[]
		id0 = np.max([c.id for c in self.watershed.catchments])
		cnt =0
		
		for cment in self.watershed.catchments:
			inlets=[inl.catchment for inl in cment.segment.inlets if inl.catchment.watershed!=cment.watershed]
			if len(inlets)>0:
				cnt = np.max((cnt,np.nanmax([i.id for i in inlets])))
		id0 = cnt
		cnt += 2*len(self.watershed.catchments)
		#recallid = id0+1
		#recordNr = connect.Recall_con.select().count() + 1
		for cment in self.watershed.catchments:
			yearly_loadings = pointsources.yearly_loadings_catchment(cment.id,engine)
			if len(cment.pointSources)>0 or yearly_loadings != {}:
				# fill timeseries entries for every pointsource substance with zeros for every month of simulation, 
				loadings={}
				for yy in range(startyear,startyear+yearcount):
					for mm in range(1,13):
						loadings[(yy,mm)]={}
						for i in range(startTSID,endTSID,2):
							loadings[(yy,mm)][i]=0.0
				if len(cment.pointSources)>0:
					## make sum of all monthly pointsource contributions to catchment
					print("Catchment {0}:{1} has {2} pointsource entries".format(cment.id,cment.localsubbasinnr,len(cment.pointSources)))
					sta=psobs.stations[cment.pointSources[0]].Copy()
					print("Pointsource {0.id}:{0.name}".format(psobs.stations[cment.pointSources[0]]))
					for i in range(1,len(cment.pointSources)):
						sta.obsOpSum(psobs.stations[cment.pointSources[i]])
						print("Pointsource {0.id}:{0.name}".format(psobs.stations[cment.pointSources[i]]))
					## fill timeseries with existing monthly data
					for dt,obs in sta.observations.items():
						#print dt,obs,psobs.stations[cment.pointSources[0]].observations[dt]
						ym=(dt.year,dt.month)
						if ym in loadings:
							for subs, sid in pointsources.psSubstances.items(): ## for each substance
								if subs in obs:
									v = obs[subs]
									if v != None:
										v *= sid[1]
										loadings[ym][sid[0]]+=v
				## add yearly "small" pointsources to loadings in the actual years of measurements
				if 	yearly_loadings != {}:
					print("Catchment {0}: apply yearly data of small pointsources".format(cment.id))
					for year, load in yearly_loadings.items(): ## for each year in yearly_loadings
						for month in range(1,13):
							ym = (year, month)
							if ym in loadings:
								for subs, sid in pointsources.psSubstances.items(): ## for each substance
									if subs in load:
										v = load[subs]
										if v != None:
											v *= sid[1]
											loadings[ym][sid[0]]+=v
				#class recTypOptions(Enum):
				#	daily = 1
				#	monthly = 2
				#	yearly = 3
				#	constant=4
				con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
				if con is not None:
					recordNr = len(self.watershed.external_inlets_recall) +1
					self.watershed.external_inlets_recall[-cment.id]=recordNr
					rec_name = get_name('pt', recordNr, cnt)
					rec_cons.append({
						'rec': recordNr,
						'id': recordNr,
						'name': rec_name,
						'gis_id': cment.id,
						'lat': cment.centroidLonLat[1],
						'lon': cment.centroidLonLat[0],
						'elev': cment.elevation,
						'area': 0,
						'ovfl': 0,
						'rule': 0})
					recs.append({'id': recordNr,
						'name': rec_name,
						'rec_typ': 2})

					rec_con_outs.append({
								'recall_con': recordNr,
								'order': 1,
								'obj_typ': con[0].value,
								'obj_id': con[1],
								'hyd_typ': "tot",
								'frac': 1})

					for yy in range(startyear, startyear+yearcount):
						for mm in range(1,13):
							ym=(yy,mm)
							dofy = datetime.datetime(yy,mm,1).timetuple().tm_yday
							if ym in loadings:
								#print ym,loadings[ym]
								rowdata = default_recall_row_data.copy()
								rowdata.update({
									"recall_rec":recordNr, 
									#"obj_type":"recall",
									#"ob_name":rec_name,
									"yr":yy,
									"jday":dofy,
									"day_mo":1, 
									"flo":0.01}) 
								if "t_step" in recall_fields:
									rowdata["t_step"]=mm
								if "mo" in recall_fields:
									rowdata["mo"] = mm
								for k,v in loadings[ym].items():
									field=fmap.get(k)
									if field is not None:
										rowdata[field] = v
								rec_data.append(rowdata)
				#recallid+=1
		engine= None
		print(f"Pointsources count={len(rec_cons)}")
		db_lib.bulk_insert(self.project_db, connect.Recall_con, rec_cons)
		db_lib.bulk_insert(self.project_db, connect.Recall_con_out, rec_con_outs)
		db_lib.bulk_insert(self.project_db, recall.Recall_rec, recs)
		db_lib.bulk_insert(self.project_db, recall.Recall_dat, rec_data)

	def updateExternalInlets_recall(self):
		rec_cons,rec_con_outs,recs,rec_data = [],[],[],[]
		recordNr = connect.Recall_con.select().count() + 1
		for cment in self.watershed.catchments:
			con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
			for inl in cment.segment.externalinlets:
				if con is not None:
					recordNr = self.addExternal_inletRecal(cment,rec_cons,recs,rec_data,transboundary=True)
					rec_con_outs.append({
								'recall_con': recordNr, 'order': 1,
								'obj_typ': con[0].value,
								'obj_id': con[1],
								'hyd_typ': "tot", 'frac': 1})
		db_lib.bulk_insert(self.project_db, connect.Recall_con, rec_cons)
		db_lib.bulk_insert(self.project_db, connect.Recall_con_out, rec_con_outs)
		db_lib.bulk_insert(self.project_db, recall.Recall_rec, recs)
		db_lib.bulk_insert(self.project_db, recall.Recall_dat, rec_data)

	def addExternal_inletRecal(self,catchment:catchments.TCatchment,rec_cons:List[Any], recs:List[Any], rec_data:List[Any],transboundary=False):
		startyear = settings.SimulationPeriod["IYR"]
		yearcount = settings.SimulationPeriod["NBYR"]
		recordNr = self.watershed.external_inlets_recall.get(catchment.id)
		if recordNr is None:
			recordNr = len(self.watershed.external_inlets_recall)+1
			self.watershed.external_inlets_recall[catchment.id] = recordNr
			if transboundary:
				rec_name = get_name('transbinl', catchment.id, 1)
			else:
				rec_name = get_name('extinl', catchment.id, 1)
			rec_cons.append({'rec': recordNr, 'id': recordNr,
						'name': rec_name,
						'gis_id': catchment.id,
						'lat': catchment.centroidLonLat[1],
						'lon': catchment.centroidLonLat[0],
						'elev': catchment.elevation,
						'area': 0, 'ovfl': 0,	'rule': 0})
			recs.append({	'id': recordNr, 'name': rec_name, 'rec_typ': 1}) # daily <==> 1
			recall_fields, default_recall_row_data = self.Recall_dat_fieldAndDefault()
			for yy in range(startyear, startyear+yearcount):
				for mm in range(1,366,53):
					rowdata = default_recall_row_data.copy()
					rowdata.update( {"recall_rec_id":recordNr,"yr":yy} )
					if "t_step" in recall_fields:
						rowdata["t_step"] = mm
					if "mo" in recall_fields:
						rowdata["mo"] = mm
					rec_data.append(rowdata)
		return recordNr

	def updateTransfer_recall(self):
		startyear = settings.SimulationPeriod["IYR"]
		yearcount = settings.SimulationPeriod["NBYR"]
		rec_cons,rec_con_outs,recs,rec_data = [],[],[],[]
		#recordNr = connect.Recall_con.select().count() + 1
		for cment in self.watershed.catchments:
			inlets = dict()
			for tr in cment.segment.transfersfrom:
				for outls in tr.outletFrom.segments:
					ocment = outls.catchment
					if ocment.watershed!=cment.watershed:
						inlets[ocment]=tr.multiplier
			if len(inlets)>0:
				con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
				if con is not None:
					for inl,mult in inlets.items():
						recordNr = self.addExternal_inletRecal(inl,rec_cons,recs,rec_data)
						rec_con_outs.append({
									'recall_con': recordNr,
									'order': 1,
									'obj_typ': con[0].value,
									'obj_id': con[1],
									'hyd_typ': "tot",
									'frac': mult})

						#recid=inl.id
						#rec_name = get_name('extinl', recid, 0)
						#rec_cons.append({
						#	'rec': recordNr,
						#	'id': recordNr,
						#	'name': rec_name,
						#	'gis_id': recid,
						#	'lat': cment.centroidLonLat[1],
						#	'lon': cment.centroidLonLat[0],
						#	'elev': cment.elevation,
						#	'area': 0,
						#	'ovfl': 0,
						#	'rule': 0})
						#recs.append({'id': recordNr,
						#	'name': rec_name,
						#	'rec_typ': 1}) # daily-1
						#for yy in range(startyear, startyear+yearcount):
						#	for mm in range(1,366,53):
						#		rowdata = {"recall_rec_id":recordNr,"yr":yy, "t_step":mm,
						#		"flo":0, "sed":0, "ptl_n":0,"ptl_p":0,
						#		"no3_n":0, "sol_p":0, "chla":0, "nh3_n":0,
						#		"no2_n":0, "cbn_bod":0, "oxy":0,"sand":0,
						#		"silt":0, "clay":0,"sm_agg":0, "lg_agg":0,"gravel":0, "tmp":0}
						#		rec_data.append(rowdata)
						#recordNr+=1
		db_lib.bulk_insert(self.project_db, connect.Recall_con, rec_cons)
		db_lib.bulk_insert(self.project_db, connect.Recall_con_out, rec_con_outs)
		db_lib.bulk_insert(self.project_db, recall.Recall_rec, recs)
		db_lib.bulk_insert(self.project_db, recall.Recall_dat, rec_data)

	def updateInlets_recall(self):
		#cnt =1
		#for cment in self.watershed.catchments:
		#	inlets=[inl.catchment for inl in cment.segment.inlets if inl.catchment.watershed!=cment.watershed]
		#	if len(inlets)>0:
		#		cnt = np.max((cnt,np.nanmax([i.id for i in inlets])))
		#cnt += 2*len(self.watershed.catchments)
		startyear = settings.SimulationPeriod["IYR"]
		yearcount = settings.SimulationPeriod["NBYR"]
		rec_cons,rec_con_outs,recs,rec_data = [],[],[],[]
		recordNr = connect.Recall_con.select().count() + 1
		for cment in self.watershed.catchments:
			inlets=[inl.catchment for inl in cment.segment.inlets if inl.catchment.watershed!=cment.watershed]
			con = CatchmentSetup.getConnection(cment,Swat_spatial_obj.ru)
			for inl in inlets:
				#con = CatchmentSetup.getWatersheadOutflow(inl)
				if con is not None:
					recordNr = self.addExternal_inletRecal(inl,rec_cons,recs,rec_data)
					rec_con_outs.append({
								'recall_con': recordNr, 'order': 1,
								'obj_typ': con[0].value,
								'obj_id': con[1],
								'hyd_typ': "tot", 'frac': 1})
					#recid=inl.id
					#rec_name = get_name('extinl', recid, 0)
					#rec_cons.append({
					#	'rec': recordNr,
					#	'id': recordNr,
					#	'name': rec_name,
					#	'gis_id': recid,
					#	'lat': cment.centroidLonLat[1],
					#	'lon': cment.centroidLonLat[0],
					#	'elev': cment.elevation,
					#	'area': 0,
					#	'ovfl': 0,
					#	'rule': 0})
					#recs.append({'id': recordNr,
					#	'name': rec_name,
					#	'rec_typ': 1}) # daily-1

					#rec_con_outs.append({
					#			'recall_con': recordNr,
					#			'order': 1,
					#			'obj_typ': con[0].value,
					#			'obj_id': con[1],
					#			'hyd_typ': "tot",
					#			'frac': 1})
					#for yy in range(startyear, startyear+yearcount):
					#	for mm in range(1,366,53):
					#		rowdata = {"recall_rec_id":recordNr,"yr":yy, "t_step":mm,
					#		"flo":0, "sed":0, "ptl_n":0,"ptl_p":0,
					#		"no3_n":0, "sol_p":0, "chla":0, "nh3_n":0,
					#		"no2_n":0, "cbn_bod":0, "oxy":0,"sand":0,
					#		"silt":0, "clay":0,"sm_agg":0, "lg_agg":0,"gravel":0, "tmp":0}
					#		rec_data.append(rowdata)
					#recordNr+=1
		db_lib.bulk_insert(self.project_db, connect.Recall_con, rec_cons)
		db_lib.bulk_insert(self.project_db, connect.Recall_con_out, rec_con_outs)
		db_lib.bulk_insert(self.project_db, recall.Recall_rec, recs)
		db_lib.bulk_insert(self.project_db, recall.Recall_dat, rec_data)

	def updateWatersheadOutput(self):
		sim_out=[]
		print("Watershead otput:")
		out_count=0
		outcments = set()
		for cment in self.watershed.catchments:
			catchmentTo = cment.catchmentTo()
			if ((catchmentTo is not None) and (catchmentTo.watershed!=self.watershed)) or (catchmentTo is None):
				outcments.add(cment)
		for cment in self.watershed.catchments:
			for tr in cment.segment.transfersfrom:
				outl = tr.segmentTo.catchment
				if outl.watershed!=cment.watershed:
					#for otfr in tr.outletFrom.segments:
					#	otfr.catchment.watershed==cment.watershed
					outcments.add(cment)
		for cment in outcments:
			con = CatchmentSetup.getOutflow(cment)
			if con is not None:
				out_count+=1
				print(f"\t{con[0].value} id={con[1]}:")
				sim_out.append({ "ob_typ" :con[0].value,"ob_typ_no":con[1], "hyd_typ": "tot","filename": f"{cment.id}.out"})
			else:
				raise Exception("Error in updateWatersheadOutput")
		print(f"\t{self.watershed.watershedName} total output count is {out_count}:")
		db_lib.bulk_insert(self.project_db, Object_prt,sim_out)
		#
		#db_lib.bulk_insert(self.project_db, Print_prt_object,sim_out)

	def hasHRUs(self):
		return connect.Hru_con.select().count() > 0

	def updateTransboundaryInlets(self):
		for cment in self.watershed.catchments:
			if len(cment.segment.externalinlets)>0:
				print("Applying transboundary inlets")
				for inl in cment.segment.externalinlets:
					if inl.id in settings.transBoundaryInlets:
						qstation=settings.transBoundaryInlets[inl.id]["QStation"]
						wqstation=settings.transBoundaryInlets[inl.id]["WQStation"]
						print(f"Extracting time series from observations: {qstation}, {wqstation}")
						QobsFileName,WqObsFileName=settings.Q_DATA,settings.WQ_DATA
						StartDate=datetime.datetime(year=settings.SimulationPeriod["IYR"],month=1,day=1) + datetime.timedelta(days=settings.SimulationPeriod["IDAF"]-1)
						EndDate=datetime.datetime(year=settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NBYR"],month=1,day=1) + datetime.timedelta(days=settings.SimulationPeriod["IDAL"]-1)
						outFileName = self.watershed.getTransboundaryInletsFileName(inl)
						transboundary.ExtractObservedLoads(QobsFileName, WqObsFileName, qstation, wqstation, StartDate, EndDate, outFileName)
	def updateLup(self):
		lup.updateLup(self)

@unique
class Methods_to_ru(Enum):
	FillTablesDefault="FillTablesDefault"		# fill defaults for all tables
	SetSimulationPeriod="SetSimulationPeriod"	# set simulation period
	FillSolParameters="FillSolParameters"		# fill SOL table with soil parameters
	SetSWATDBTables="SetSWATDBTables"			# fills values of FERTTABLE, CROPTABLE, URBANTABLE and TILLTABLE for MDB_TO_SWAT program
	updateWatershedCoefficients="updateWatershedCoefficients"
	import_geom="import_geom"					#


	FillHRUParameters="FillHRUParameters"		# fill HRU table parameters
	FillWeatherTables="FillWeatherTables"		# prepare weather tables (SubPCP...)
	FillWgn="FillWgn"							# fill weather generator tables
	FillCST="FillCST"							# fill cst table
	FillSubParameters="FillSubParameters"		# fill SUB tables
	FillRteParameters="FillRteParameters"		# fill RTE tables
	UpdateReservoirs="updateReservoirs"			# update reservoir parameters in RES table
	UpdateLakes="updateLakes"					# update lake parameters in PND table
	UpdateWetlands="updateWetlands"				# update wetland parameters
	FillInlets="FillInlets"						# prepare inlets for setup interaction
	
	FillCHMParameters="FillCHMParameters"		# fill CHM table with soil chemistry data
	FillMGTParameters="FillMGTParameters"		# fill MGT1 table for crop/urban division
	UpdateManagement="updateManagement"			# fill MGT2 and MGT1 for management practices including fertilization
	UpdateGW_NPConcentration="updateGW_NPConcentration"				# fill initial groundwater nutrient concentration in GW tables
	UpdatePrecipCorrection="updatePrecipCorrection"					# fill precipitation correction to RFINC fields of SUB tables
	UpdateDrainage="updateDrainage"				# fills drainage parameters (TDRAIN,DDRAIN,GDRAIN) to MGT1 table DRAINMOD parameters, note that updateDrainage should be called anyway, because parameter DDRAIN regulates the presence of drains!!
	UpdateAtmosphericDeposition="updateAtmosphericDeposition"		# fils ATMDEP table with per subbasin data for atmoshperic deposition
	UpdateBufferStrips="updateBufferStrips"		# updates buffer strips, settings.FILTERSTRIP_USE_VFSI regulates the method of application
	
	SetDefaultCoefficients="SetDefaultCoefficients"					# applies default values of SWAT coefficients
	UpdateRegionalCoefficients="updateRegionalCoefficients"			# this procedure applies coefficients by hydrological regions
	UpdateCoefficientsByCatchment="updateCoefficientsByCatchment"	# this procedure applies coefficient by catchmentID
	FillPointSources="FillPointSources"			# prepare empty point sources
	UpdateMonthlyPointSources="updateMonthlyPointSources"			# applies monthly point source data
	UpdateWUS="updateWUS"						# applies water usage data to WUS table
	UpdateLup="updateLup"						# applies landuse update


All_Methods=[op for op in Methods_to_ru]
None_Methods=[]
def itemInList(method,methodList):
	if isinstance(method, str):
		return method in [i.value.upper() for i in methodList]
	else:
		return method in methodList

def fill_and_write_SWAT_Plus_setups(project, watershednamelist = [], actionlist = [], typestosave = [], skipactions = []):
	"""
	procedure executes main loop over watersheds; fills information in sqlite file of the setup and writes SWATPlus setup files
	project: catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	actionlist  - list of names of SqliteSetup procedures to execute, if [] then execute all
	"""
	if not os.path.exists(settings.setupsDir):
		print("Creating directory of watersheds:"+settings.setupsDir)
		os.makedirs(settings.setupsDir)
	print("Root directory of watersheds:"+settings.setupsDir)
	############################################################################################
	## Here starts main for loop over the watersheds that fills mdb file and creates SWAT setup#
	############################################################################################
	errorws = []
	
	for wID, wshed in project.watersheds.items():
	## Here by selective if statements one can manually control which setups to regenerate
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			try:
				sqliteDB = SqliteSetup(wshed)
				print("===============================================================")
				print("START PREPARATION OF WATERSHED:", wshed.ProjectName())
				print("===============================================================")
				for methodname in All_Methods:
					if actionlist == [] or (itemInList(methodname,actionlist) and (not itemInList(methodname,skipactions))):
					#methodname.upper() in [act.upper() for act in actionlist]) and 
					#(methodname.upper() not in [act.upper() for act in skipactions]):
						method = getattr(sqliteDB, methodname.value, None)
						if method != None:
							print(f"Running {methodname}")
							method()
						else:
							pass
							#print("WARNING: INCORRECTMETHODNAME", methodname)
				if config.SelectedSWATVersion.PAIC<7:
					api = WriteFiles(sqliteDB.dbFilePath())
				else:
					api = WriteFiles(sqliteDB.dbFilePath(), sqliteDB.EditorVersion)
				api.write()
				#sqliteDB.WriteSWATsetup(typestosave=typestosave)	# this procedure writes SWAT setup text files!
				#sqliteDB.scriptsettings_to_SWATsetup()
				sqliteDB.updateTransboundaryInlets()				# procedure update transboundary inlets
			except Exception as e:
				raise
				print(e)
				print(f"Unexpected error: {e}")
				errorws.append(wshed)
	if len(errorws)>0:
		print("!!!!!!!!!!!!!!!!!!!!!")
		print("ERRORS in WATERSHEDS:")
		for ews in errorws:
			print(ews.ProjectName())
		
