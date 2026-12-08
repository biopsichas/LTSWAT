# -*- coding: utf-8 -*-

import sys, os
import settings
import catchments
import pandas as pnd
import datetime
import management
import measureFunctions
import numpy as np
import PG_helper
import copy
from scipy.spatial import cKDTree

from enum import Enum, unique
from typing import Set, Any, List, Dict, Iterable, Optional, Tuple, NamedTuple

from measureFunctions import HRULevelMeasure, combined_testfunction_and, \
	generic_alternative_mng_test_hru, genericFilter, apply_alternative_management, \
	addgrassedwaterway,addfilterstrip,IsAgricultural, \
	changefertilization, changefertilization, islightsoil, \
	changeGroupLanduseCode,changeLanduseCode,testLanduseGroupChange, \
	changeToWetlands, testLanduseChange, addtiledrain, addmanageddrainage

# List of alternative managements
# Catch crops (Measure 1 in 2014/2015)
measure_catchcrops = HRULevelMeasure(
	name = "Catch crops",
	mgtid = 'catchcrops',
	plantnmg = ("measures","plantmng_catchcrops"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru,genericFilter]),
	modifyfunction = apply_alternative_management
)
# PLant cover in winter (Measure 2 in 2014/2015)
measure_plant_cover_in_winter = HRULevelMeasure(
	name = "Plant cover in winter",
	mgtid = 'plantcoverinwinter',
	plantnmg = ("measures", "plantmng_plantcoverinwinter"),
	luclass = ("measures", "luclass_plantcoverinwinter"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru,genericFilter]),
	modifyfunction = apply_alternative_management
)
# Planting of winter crops (Measure 3 in 2014/2015)
measure_planting_of_winter_crops = HRULevelMeasure(
	name = "Planting of winter crops",
	mgtid = 'plantingofwintercrops',
	plantnmg = ("measures", "plantmng_plantingofwintercrops"),
	luclass = ("measures", "luclass_plantingofwintercrops"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru,genericFilter]),
	modifyfunction = apply_alternative_management
)
# No plough technology (Measure 8 in 2014/2015)
measure_no_plough_technology = HRULevelMeasure(
	name = "No plough technology",
	mgtid = 'noploughtechnology',
	plantnmg = ("measures", "plantmng_noploughtechnology"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru,genericFilter]),
	modifyfunction = apply_alternative_management
)

# Substituting autumn ploughing with spring ploughing (Measure 9 in 2014/2015)
measure_substituting_autumn_ploughing_with_spring_ploughing= HRULevelMeasure(
	name = "Substituting autumn ploughing with spring ploughing",
	mgtid = 'substitutingautumnploughingwithspringploughing',
	plantnmg = ("measures", "plantmng_substitutingautumnploughingwithspringploughing"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru, islightsoil, genericFilter]),
	modifyfunction = apply_alternative_management
)
# Postponing a sod ploughing to late autumn (Measure 10 in 2014/2015)
measure_postponing_a_sod_ploughing_to_late_autumn= HRULevelMeasure(
	name = "Postponing a sod ploughing to late autumn",
	mgtid = 'postponingasodploughingtolateautumn',
	plantnmg = ("measures", "plantmng_postponingasodploughingtolateautumn"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru, islightsoil, genericFilter]),
	modifyfunction = apply_alternative_management
)

measure_change_fertilization = HRULevelMeasure(
	name = "Fertilization parameters",
	testfunction = combined_testfunction_and([IsAgricultural, genericFilter]),
	modifyfunction = changefertilization
)

measure_grassedwaterways = HRULevelMeasure(
	name = "Grassed waterways",
	testfunction = combined_testfunction_and([IsAgricultural, genericFilter]),
	modifyfunction = addgrassedwaterway
)

measure_filterstrips = HRULevelMeasure(
	name = "filterstrips",
	testfunction = combined_testfunction_and([IsAgricultural, genericFilter]),
	modifyfunction = addfilterstrip
)

measure_landuse_conversion_group = HRULevelMeasure(
	name = "Landuse group conversion",
	testfunction = combined_testfunction_and([testLanduseGroupChange, genericFilter]),
	modifyfunction = changeGroupLanduseCode
)

measure_landuse_conversion = HRULevelMeasure(
	name = "Landuse conversion",
	testfunction = combined_testfunction_and([testLanduseChange, genericFilter]),
	modifyfunction = changeLanduseCode
)

measure_landuse_conversion_to_sedimentation_ponds_and_wetlands= HRULevelMeasure(
	name = "Landuse conversion to sedimentation ponds and wetlands",
	testfunction = combined_testfunction_and([testLanduseChange, genericFilter]),
	modifyfunction = changeToWetlands
)

measure_fertilizertiming = HRULevelMeasure(
	name = "Fertilizer timing",
	mgtid = 'fertilizertiming',
	plantnmg = ("measures", "plantmng_fertilizertiming_v2"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru,genericFilter]),
	modifyfunction = apply_alternative_management
)

measure_tiledrain = HRULevelMeasure(
	name = "Tiledrains",
	testfunction = genericFilter,# combined_testfunction_and([IsAgricultural, genericFilter]),
	modifyfunction = addtiledrain
)

measure_managed_drainage = HRULevelMeasure(
	name = "Manageddrainage",
	testfunction = combined_testfunction_and([IsAgricultural, genericFilter]),
	modifyfunction = addmanageddrainage
)

measure_pesticides = HRULevelMeasure(
	name = "Pesticides",
	mgtid = 'pesticides',
	plantnmg =  ("measures", "plantmng_pesticides"),
	testfunction = combined_testfunction_and([generic_alternative_mng_test_hru, genericFilter]),
	modifyfunction = apply_alternative_management
)






class adps_commands(Enum):
	add = "add"
	overwrite = "overwrite" 
	remove = "remove"
	disable = "none"


class Measures:
	def __init__(self, project:catchments.TProject, aditionalSettings={}):
		self.project = project
		ms = getattr(settings,"Measure_WetlandsSetting", None)
		if ms is not None: ms.apply = False
		self.project.alternative_managements.clear()
		self.LoadAdditionalPlants()
		self.LoadLightSoilFlags()

	def LoadAdditionalPlants(self):
		table = getattr(settings, "Measures_AdditionalPlants", None)
		if table is not None:
			print('Reading additional plants for measures')
			self.project.additionalplants = PG_helper.readSqlAsTable(f'select * from {table[0]}.{table[1]}')

	def LoadLightSoilFlags(self):
		table = getattr(settings, "Measures_LightSoils", None)
		if table is not None:
			print('Reading light/heavy soil flags for measures')
			df = PG_helper.readSqlAsTable(f'select * from {table[0]}.{table[1]}')
			self.project.lighsoilflags = set()
			for i, r in df.iterrows():
				if str(r['lightheavy']).strip() == "L":
					self.project.lighsoilflags.add(r['snam'].upper())


	def implement_aditional_point_sources(self,
		monthly_catchment_table = ("point_sources","ps_month_catchment"),
		yearly_catchment_table=("point_sources", "ps_year_catchment"),
		yearly_data_table=("point_sources", "ps_year_data"),
		ADPS_MONTHLY_FILE=settings.commonDataDir + "PointSources/monthly_measures.txt",
		COMB_MONTHLY_FILE=settings.commonDataDir + "PointSources/comb_monthly_measures.txt",
		ADPS_YEARLY_FILE=settings.commonDataDir + "PointSources/Small_PointSources_measures.txt"):
		print(f'Implement measure aditional point sources')
		searchDistance= 10
		command_names = ["add", "overwrite", "remove", "none"]
		monthly_ps_file_name = settings.PS_MONTHLY_FILE
		aditional_monthly_ps_file_name = ADPS_MONTHLY_FILE
		result_monthly_ps_file_name = COMB_MONTHLY_FILE
		def read_stations_and_data(m_ps_file_name,parse_dates="DATE"):
			fn = os.path.splitext(m_ps_file_name)[0]
			fn_st = fn+".sta"
			fn_stData = fn+".txt"
			if os.path.exists(fn_st) and os.path.exists(fn_stData):
				st = pnd.read_csv(fn_st,sep="\t")
				if parse_dates is not None:
					st_data = pnd.read_csv(fn_stData, na_values=["-"], sep='\t',skiprows=[1],header=0,
								parse_dates=[parse_dates])#, 
								#date_parser=lambda x: datetime.datetime.strptime(x, "%Y.%m.%d"))
				else:
					st_data = pnd.read_csv(fn_stData, sep='\t',header=0)
				return st, st_data
			else:
				if not os.path.exists(fn_st):
					print(f'Warning: Point source station file {fn_st} does not exists!')
				if not os.path.exists(fn_stData):
					print(f'Warning: Point source data file {fn_stData} does not exists!')
				return None, None
		#aditional_monthly_file_name
		st,st_data = read_stations_and_data(monthly_ps_file_name)
		ad_st,ad_st_data = read_stations_and_data(aditional_monthly_ps_file_name)
		if st is not None and st_data is not None and ad_st is not None and ad_st_data is not None:
			#check_common_coords()
			st_kd_tree = cKDTree(np.column_stack((np.array(st["X"]), np.array(st["Y"]))))
			ad_st_kd_tree = cKDTree(np.column_stack((np.array(ad_st["X"]), np.array(ad_st["Y"]))))
			sdm = ad_st_kd_tree.sparse_distance_matrix(st_kd_tree, searchDistance,output_type='dict')
			addrow_row = {}
			for k,v in sdm.items():
				rl = addrow_row.get(k[0])
				if rl is None:
					rl = []
					addrow_row[k[0]] = rl
				rl.append(k[1])
			# if multiple, check name
			for k,rl in addrow_row.items():
				if len(rl)>1:
					st_name_ad = ad_st.iloc[k,1].lower()
					for rnr in rl:
						st_name = st.iloc[k,1].lower()
						if st_name_ad==st_name:
							rl.clear()
							rl.append(rnr)
							break
					# if has no same name the take first
					if len(rl)>1:
						rnr = rl[0]
						rl.clear()
						rl.append(rnr)
			# check corresponding statin is unique
			cor_st_nr= set()
			remove_list = set()
			for k,rl in addrow_row.items():
				if rl[0] in cor_st_nr:
					remove_list.add(k)
				cor_st_nr.add(rl[0])
			for r in remove_list: addrow_row.pop(r, None)
		
			station_last_id = np.max(np.array(st["ID"]).astype(np.int32))

			def add_new_station(ad_row):
				nonlocal station_last_id
				station_last_id +=1
				rows_to_copy = ad_st[ad_st["ID"]==ad_row.ID].copy()
				rows_to_copy["ID"] = station_last_id
				return rows_to_copy

			#update_point_sources()
			ad_st_noCommand = ad_st.drop(columns=["command"])
			removedRows = set()
			for i,ad_row in enumerate(ad_st.itertuples()):
				if ad_row.command==adps_commands.add.value:
					station_last_id += 1
					# add new station to the existing ones
					ad_st_noCommand.iloc[i, 0] = station_last_id
					st = st.append(ad_st_noCommand.iloc[i])

					# new data rows filtered by the current ad_row.ID and change ID to the new one
					new_data_rows = ad_st_data[ad_st_data["ID"] == ad_row.ID].copy()
					new_data_rows["ID"] = station_last_id

					# add new data rows to the existing ones
					st_data = st_data.append(new_data_rows)
				elif ad_row.command==adps_commands.overwrite.value:
					rl = addrow_row.get(i)
					if rl is not None:
						st_id = st.iloc[rl[0],0]
						st_data = st_data[st_data["ID"] != st_id]
						st_data = st_data.append(ad_st_data[ad_st_data["ID"]==ad_row.ID])
						st.iloc[rl[0]] = ad_st_noCommand.iloc[i]
						st.iloc[rl[0],0] = st_id
					else:
						add_new_station(ad_row)
						ad_st_noCommand.iloc[i,0] = station_last_id
						st = st.append(ad_st_noCommand.iloc[i])
				elif ad_row.command==adps_commands.remove.value:
					rl = addrow_row.get(i)
					if rl is not None:
						st_id = st.iloc[rl[0],0]
						st_data = st_data[st_data["ID"] != st_id]
						removedRows.add(rl[0])
			st = st.drop(st.iloc[list(removedRows)].index)
			# Write monthly file
			fn = os.path.splitext(COMB_MONTHLY_FILE)[0]
			data_fn, st_fn = fn+".txt", fn+".sta"
			st.to_csv(st_fn, sep="\t", index=False)
			header = st_data.drop(st_data.index).to_csv(index=False, sep="\t")
			with open(monthly_ps_file_name,"r") as f:
				f.readline()
				comments = f.readline()
			with open(data_fn,"w",newline='\n') as f:
				f.write(header.strip())
				f.write("\n")
				f.write(comments)
				st_data.to_csv(f, sep="\t", date_format="%Y.%m.%d",
						index=False, header=False, na_rep="-")
			settings.PS_MONTHLY_FILE = COMB_MONTHLY_FILE
			settings.PS_catchment_table = monthly_catchment_table
		
			import pointsources, observations
			pointsources.pointSourcesbyCatchments(PS_station_file=settings.PS_MONTHLY_FILE,
													PS_catchment_table=settings.PS_catchment_table)
			pointsources.ReadPointSourceIDs(self.project, settings.PS_catchment_table)
			self.project.pointsources = observations.TObservationData()
			self.project.pointsources.ReadFromFile(settings.PS_MONTHLY_FILE)
		#==============================================================
		#
		#aditional_yearly_data
		#==============================================================
		if ADPS_YEARLY_FILE is None:
			return None
		ad_st,ad_st_data = read_stations_and_data(ADPS_YEARLY_FILE,parse_dates=None)
		if ad_st is None or ad_st_data is None:
			return None
		engine = settings.pg_engine()
		#Create new data table
		SQLtxt ="DROP TABLE IF EXISTS {new_ps_yearly}; CREATE TABLE {new_ps_yearly} AS TABLE {old_ps_year};".format(
			new_ps_yearly=PG_helper.getCompleteTableName(yearly_data_table),
			old_ps_year=PG_helper.getCompleteTableName(settings.PS_YEARLY))
		PG_helper.executeSQL(SQLtxt,engine)
		# load data
		SQLtxt ="select * From {new_ps_yearly}".format(new_ps_yearly=PG_helper.getCompleteTableName(yearly_data_table))
		st_data = PG_helper.readSqlAsTable(SQLtxt,engine)
		
		st_kd_tree = cKDTree(np.column_stack((np.array(st_data["x"]), np.array(st_data["y"]))))
		ad_st_kd_tree = cKDTree(np.column_stack((np.array(ad_st["X"]), np.array(ad_st["Y"]))))
		sdm = ad_st_kd_tree.sparse_distance_matrix(st_kd_tree, searchDistance,output_type='dict')
		
		data_kd_tree = cKDTree(np.column_stack((np.array(ad_st_data["x"]), np.array(ad_st_data["y"]))))
		sdata_dm = ad_st_kd_tree.sparse_distance_matrix(data_kd_tree, searchDistance,output_type='dict')

		ad_st_noCommand = ad_st.drop(columns=["command"])
		removedRows = set()
		for i,ad_row in enumerate(ad_st.itertuples()):
			if ad_row.command==adps_commands.add.value:
				pass
			elif ad_row.command==adps_commands.overwrite.value:
				pass
			elif ad_row.command==adps_commands.remove.value:
				pass
		settings.PS_YEARLY_CATCHMENT_TABLE = yearly_catchment_table
		settings.PS_YEARLY = yearly_data_table
		pointsources.yearlypointSourcesbyCatchments()
		## very slow
		##st_data.to_sql(settings.PS_YEARLY[1].lower(),engine,schema=settings.PS_YEARLY[0], if_exists='replace', index=False)
		## solved https://stackoverflow.com/questions/23103962/how-to-write-dataframe-to-postgres-table
		#st_data.head(0).to_sql(settings.PS_YEARLY[1].lower(),engine,schema=settings.PS_YEARLY[0], if_exists='replace', index=False) 
		#conn = engine.raw_connection()
		#cur = conn.cursor()
		#import io
		#output = io.StringIO()
		#st_data.to_csv(output, sep='\t', header=False, index=False)
		#output.seek(0)
		##contents = output.getvalue()
		##schema??
		##cur.copy_from(output, PG_helper.getCompleteTableName(settings.PS_YEARLY))#, null="") # null values become ''
		#conn.commit()
		#pointsources.yearlypointSourcesbyCatchments()
		return None


	def implementMeasure(self, measuredefinition:measureFunctions.HRULevelMeasure,
					  watershednamelist = [], 
					  application_fraction = 1.0, **x):
		print(f'Implement measure {measuredefinition.name}')
		for wID, wshed in self.project.watersheds.items():
			if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
				for cment in wshed.catchments:
					print(f'Total HRU COUNT in catchment {cment.id} before update :{len(cment.HRUs)}')
					measureFunctions.ApplyMeasureToCatchment(measuredefinition, cment, application_fraction,**x)
					print(f'Total HRU COUNT in catchment {cment.id} after update :{len(cment.HRUs)}')


	def introduction_of_sedimentation_ponds_and_wetlands(self,
				watershednamelist = [],
				landuse_to_wetland={}):
		# #fields
		# hru_ps:			#fraction of HRU area at principal spillway
		# dp_ps:			#Average depth of water at principal spillway
		# hru_es:			#Fraction of HRU area at emergency spillway
		# dp_es			#Average depth of water at emergency spillway
		# k				#Hydraulic conductivity of the reservoir bottom
		# evap			#Lake evaporation coefficient
		# vol_area_co 	#Volume-surface area coefficient for HRU impoundment
		# vol_dp_a 		#Volume-depth coefficient for HRU impoundment
		# vol_dp_b 		#Volume-depth coefficient for HRU impoundment
		# hru_frac 		#Fraction of HRU that drains into impoundment
		print(f'Implement measure Introduction_of_sedimentation_ponds_and_wetlands')
		for wID, wshed in self.project.watersheds.items():
			if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
				wshed.LU2Wetland = copy.deepcopy(landuse_to_wetland)
		#if not hasattr(settings,"Measure_WetlandsSetting"):
		#	print("WARNING: there are NO settings for introduction of sedimentation ponds and wetlands")
		#	return None
		#else:
		#	settings.Measure_WetlandsSetting.apply = True



