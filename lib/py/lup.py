# -*- coding: utf-8 -*-
"""
Created on Mon May 26 09:59:06 2014
landuse update routines
@author: Juris
"""
#import arcpy
#from gdbtools import CreateDataWorkspace
import sys, os
import pandas as pnd
import numpy as np
import settings
import PG_helper
import datetime
sys.path.append(settings.swatplus_editor_source+"\\api\\")
from helpers import utils
from fileio.decision_table import D_table_dtl

lup_dtl_template = """name                     conds      alts      acts  
lu_change_hru_fr_{scen}           2         1         1  
var                        obj   obj_num           lim_var            lim_op     lim_const      alt1      
jday                      null         0              null                 -       {jd}         =         
year_cal                  null         0              null                 -     {year}         =          
act_typ                    obj   obj_num              name            option         const        const2                fp  outcome           
hru_fr_update             null         0    lu_change_1-90  ls_unit_{scen}.ele       0.00000       0.00000  rout_unit_{scen}.ele  y"""


def prepareLUPbyCatchments():
	"""
	routine prepares landuse updates for landuse groups per catchment
	routine requires two landuse polygon feature classes (e.g.CORINE)
	and remapping of the classes to general landuse groups as defined
	in settings.groupCodeXXX variables
	"""
	
	SQLtxt_Intersect="""DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS
	WITH 
	tbl1 AS (SELECT p1.*, p2.{grField}
		FROM {dataTBL} AS p1 LEFT OUTER JOIN {lookupTBL} AS p2 
		ON (p1.{codeField}=p2.{lkpField})
	),
	tbl2 AS (SELECT p1.{CatchID}, p2.{grField}, p2.{codeField},
		CASE WHEN ST_CoveredBy(p2.shape, p1.shape) 
		THEN p2.shape ELSE ST_Multi( ST_Intersection(p1.shape, p2.shape)) END AS shape
		FROM {CatchShapeTBL} AS p1 LEFT OUTER JOIN tbl1 AS p2
		ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape))
	)
	SELECT p1.*, ST_Area(p1.shape) as shape_area FROM tbl2 as p1;
	--Query returned successfully in 6 min 56 secs.
	"""
	
	engine = settings.pg_engine()
	print(f"Intersecting landuse:{settings.LanduseUpdate.classes_1} with catchments")
	SQLtxt = SQLtxt_Intersect.format(
			resTBL = PG_helper.getCompleteTableName(settings.LanduseUpdate.catchments_1),
			dataTBL=PG_helper.getCompleteTableName(settings.LanduseUpdate.classes_1),
			lookupTBL=PG_helper.getCompleteTableName(settings.LanduseUpdate.lookup_table),
			codeField=settings.LanduseUpdate.lu_1_field,
			grField=settings.LanduseUpdate.groupfield,
			lkpField = settings.LanduseUpdate.lookupfield,
			CatchShapeTBL = PG_helper.getCompleteTableName(settings.CatchmentFile),
			CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	print("Calculating per catchment landuse group statistics")
	SQLtxtSum = """SELECT {CatchID},{grField}, sum({areaField}) as {areaField} 
	FROM {dataTBL} group by {CatchID},{grField} order by 1,2;
	"""
	dataDict = {"dataTBL":PG_helper.getCompleteTableName(settings.LanduseUpdate.catchments_1),
			"grField":settings.LanduseUpdate.groupfield.lower(),
			"CatchID":settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower(),
			"areaField":"shape_area".lower()}
	SQLtxt = SQLtxtSum.format(**dataDict)
	tbl = PG_helper.readSqlAsTable(SQLtxt,engine=engine)
	tbl[dataDict["grField"]] = [i.lower() for i in tbl[dataDict["grField"]]]
	tbl = pnd.pivot_table(tbl, values=dataDict["areaField"], 
					index=[dataDict["CatchID"]],
					columns=[dataDict["grField"]], aggfunc=np.sum)
	PG_helper.DropTable(settings.LanduseUpdate.table_1[1],settings.LanduseUpdate.table_1[0],engine=engine)
	tbl.to_sql("{0}".format(settings.LanduseUpdate.table_1[1].lower()),
			con=engine,schema='{0}'.format(settings.LanduseUpdate.table_1[0]),index=True )
	#--------------------------------------------------------------------------------
	print(f"Intersecting landuse:{ settings.LanduseUpdate.classes_2} with catchments")
	SQLtxt = SQLtxt_Intersect.format(
			resTBL = PG_helper.getCompleteTableName(settings.LanduseUpdate.catchments_2),
			dataTBL=PG_helper.getCompleteTableName(settings.LanduseUpdate.classes_2),
			lookupTBL=PG_helper.getCompleteTableName(settings.LanduseUpdate.lookup_table),
			codeField=settings.LanduseUpdate.lu_2_field,
			grField=settings.LanduseUpdate.groupfield,
			lkpField = settings.LanduseUpdate.lookupfield,
			CatchShapeTBL = PG_helper.getCompleteTableName(settings.CatchmentFile),
			CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	)
	PG_helper.executeSQL(SQLtxt,engine=engine)
	print("Calculating per catchment landuse group statistics")
	dataDict = {"dataTBL":PG_helper.getCompleteTableName(settings.LanduseUpdate.catchments_2),
			"grField":settings.LanduseUpdate.groupfield.lower(),
			"CatchID":settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower(),
			"areaField":"shape_area".lower()}
	SQLtxt = SQLtxtSum.format(**dataDict)
	tbl = PG_helper.readSqlAsTable(SQLtxt,engine=engine)
	tbl[dataDict["grField"]] = [i.lower() for i in tbl[dataDict["grField"]]]
	tbl = pnd.pivot_table(tbl, values=dataDict["areaField"], 
					index=[dataDict["CatchID"]],
					columns=[dataDict["grField"]], aggfunc=np.sum)
	PG_helper.DropTable(settings.LanduseUpdate.table_2[1],settings.LanduseUpdate.table_2[0],engine=engine)
	tbl.to_sql("{0}".format(settings.LanduseUpdate.table_2[1].lower()),
			con=engine,schema='{0}'.format(settings.LanduseUpdate.table_2[0]),index=True )
	engine = None
	#arcpy.env.overwriteOutput = True
	#print(f"Intersecting landuse:{settings.LanduseUpdate.classes_1} with catchments")
	#CreateDataWorkspace(settings.LanduseUpdate.catchments_1)
	#arcpy.Intersect_analysis([settings.LanduseUpdate.classes_1, settings.CatchmentFile], 
	#					  settings.LanduseUpdate.catchments_1,"ALL","#","INPUT")
	#print(f"Intersecting landuse:{ settings.LanduseUpdate.classes_2} with catchments")
	#CreateDataWorkspace(settings.LanduseUpdate.catchments_2)
	#arcpy.Intersect_analysis([settings.LanduseUpdate.classes_2, settings.CatchmentFile], 
	#					  settings.LanduseUpdate.catchments_2,"ALL","#","INPUT")

	#print("Calculating per catchment landuse group statistics")

	### Statistics_analysis having two case fields gives me crash of arcpy or arcmap on joined table, 
	###therefore I add one field (GROUPCODE) and do statistics on not joined feature class
	### making groupcode for  feature class LanduseUpdate.catchments_1
	#fields=arcpy.ListFields(settings.LanduseUpdate.catchments_1)
	#if not settings.LanduseUpdate.groupfield.upper() in [f.name.upper() for f in fields]:
	#	arcpy.AddField_management(settings.LanduseUpdate.catchments_1, 
	#						settings.LanduseUpdate.groupfield, "TEXT", "#", "#", "#", "#", "NULLABLE", "NON_REQUIRED", "#")
	#arcpy.MakeFeatureLayer_management (settings.LanduseUpdate.catchments_1, "LUlayer")
	#arcpy.AddJoin_management("LUlayer",settings.LanduseUpdate.lu_1_field,
	#					  settings.LanduseUpdate.lookup_table,settings.LanduseUpdate.lookupfield,"KEEP_ALL")
	#bn1=arcpy.Describe(settings.LanduseUpdate.catchments_1).basename
	#bn2=arcpy.Describe(settings.LanduseUpdate.lookup_table).basename
	#arcpy.CalculateField_management("LUlayer", bn1+"."+settings.LanduseUpdate.groupfield, "!"+bn2+"."+settings.LanduseUpdate.groupfield+"!", "PYTHON_9.3", "#")
	#arcpy.Delete_management("LUlayer")

	### making groupcode for  feature class LanduseUpdate.catchments_2
	#fields=arcpy.ListFields(settings.LanduseUpdate.catchments_2)
	#if not settings.LanduseUpdate.groupfield.upper() in [f.name.upper() for f in fields]:
	#	arcpy.AddField_management(settings.LanduseUpdate.catchments_2,settings.LanduseUpdate.groupfield,"TEXT","#","#","#","#","NULLABLE","NON_REQUIRED","#")
	#arcpy.MakeFeatureLayer_management (settings.LanduseUpdate.catchments_2, "LUlayer")
	#arcpy.AddJoin_management("LUlayer",settings.LanduseUpdate.lu_2_field,settings.LanduseUpdate.lookup_table,settings.LanduseUpdate.lookupfield,"KEEP_ALL")
	#bn1=arcpy.Describe(settings.LanduseUpdate.catchments_2).basename
	#bn2=arcpy.Describe(settings.LanduseUpdate.lookup_table).basename
	#arcpy.CalculateField_management("LUlayer",bn1+"."+settings.LanduseUpdate.groupfield,"!"+bn2+"."+settings.LanduseUpdate.groupfield+"!","PYTHON_9.3","#")
	#arcpy.Delete_management("LUlayer")
	
	### Statistics_analysis having two case fields gives me crash of arcpy or arcmap on joined table, therefore I add one field (GROUPCODE) and do statistics on not joined feature class
	#print("Pivot statistics for Landuse 1")
	#temptable="in_memory/table1"
	#arcpy.Statistics_analysis(settings.LanduseUpdate.catchments_1,temptable, "Shape_Area SUM","{0};{1}".format(
	#						   settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
	#						   settings.LanduseUpdate.groupfield))
	##	fields=arcpy.ListFields(temptable)
	#arcpy.PivotTable_management(temptable,
	#						 settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
	#						 settings.LanduseUpdate.groupfield,"SUM_Shape_Area",
	#						 settings.LanduseUpdate.table_1)
	#arcpy.Delete_management(temptable)

	#print("Pivot statistics for Landuse 2")
	#temptable="in_memory/table2"
	#arcpy.Statistics_analysis(settings.LanduseUpdate.catchments_2,temptable,"Shape_Area SUM",
	#					   "{0};{1}".format(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
	#					  settings.LanduseUpdate.groupfield))
	##	fields=arcpy.ListFields(temptable)
	#arcpy.PivotTable_management(temptable,
	#						 settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
	#						 settings.LanduseUpdate.groupfield,"SUM_Shape_Area",
	#						 settings.LanduseUpdate.table_2)
	#arcpy.Delete_management(temptable)



def ReadLupFractions(self):
	"""
	method of cathcments.Tproject reads lup update fractional coefficients from settings.LanduseUpdate.update_fractions
	it reads for each catchment landuse areas from settings.LanduseUpdate.table_1 and settings.LanduseUpdate.table_2
	"""
	for cment in self.catchments.values():
		cment.lupupdate={}
	if (getattr(settings.LanduseUpdate,"table_1","None") is None) or (getattr(settings.LanduseUpdate,"table_2","None") is None):
		print(f"WARNING: there are no land use changes in the project!")
	else:
		engine = settings.pg_engine()
		print(f"Reading landuse changes from {settings.LanduseUpdate.table_1} to {settings.LanduseUpdate.table_2}")
		cidF=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower()
		lu_groups0 = set( lug.lower() for lug in self.mgtproj.fertproj.lugroups.values())
		SQLtxt_1 = "SELECT * FROM {dataTBL};".format(dataTBL=PG_helper.getCompleteTableName(settings.LanduseUpdate.table_1))
		SQLtxt_2 = "SELECT * FROM {dataTBL};".format(dataTBL=PG_helper.getCompleteTableName(settings.LanduseUpdate.table_2))
		for SQLtxt in [SQLtxt_1,SQLtxt_2]:
			tbl = PG_helper.readSqlAsTable(SQLtxt,engine=engine)
			tbl_col = tbl.columns
			lu_groups = lu_groups0.intersection(set(tbl_col))
			tbl_col = dict([ (cn,i) for i,cn in  enumerate(tbl_col)])
			cidFNr = tbl_col[cidF]
			lu_groups = [ (tbl_col[lug],lug) for lug in lu_groups]
			for row in tbl.itertuples(index=False):
				cid=row[cidFNr]
				if cid in self.catchments:
					cment=self.catchments[cid]
					for colNr, lug in lu_groups: ## for each of the landuse groups
						if not lug.upper() in cment.lupupdate:
							cment.lupupdate[lug.upper()] = []
						f=row[colNr]
						if (f is not None)and(not np.isnan(f)) and not pnd.isna(f):
							cment.lupupdate[lug.upper()].append(f)
		engine=None


def writeLsUnitEle(filename, lsu_eles):
	if len(lsu_eles)> 0:
		with open(filename, 'w') as file:
			file.write("{filename}\n".format(filename=os.path.basename(filename)))#self.get_meta_line())
			file.write(utils.int_pad("id"))
			file.write(utils.string_pad("name", direction="left"))
			file.write(utils.code_pad("obj_typ"))
			file.write(utils.int_pad("obj_typ_no"))
			file.write(utils.num_pad("bsn_frac"))
			file.write(utils.num_pad("sub_frac"))
			file.write(utils.num_pad("reg_frac"))
			file.write("\n")

			i = 1
			for row in sorted(lsu_eles, key=lambda x:x['id']):
				file.write(utils.int_pad(i))
				i += 1
				file.write(utils.string_pad(row['name'], direction="left"))
				file.write(utils.code_pad(row['obj_typ']))
				file.write(utils.int_pad(row['obj_typ_no'], default_pad=10))
				file.write(utils.exp_pad(row['bsn_frac'], use_non_zero_min=True))
				file.write(utils.num_pad(row['sub_frac']))
				file.write(utils.num_pad(row['reg_frac']))
				file.write("\n")

def writeRoutUnitEle(filename, elem_subs):
	if len(elem_subs) > 0:
		with open(filename, 'w') as file:
			file.write("{filename}\n".format(filename=os.path.basename(filename)))  # self.get_meta_line())
			file.write(utils.int_pad("id"))
			file.write(utils.string_pad("name", direction="left"))
			file.write(utils.code_pad("obj_typ"))
			file.write(utils.int_pad("obj_id"))
			file.write(utils.num_pad("frac"))
			file.write(utils.string_pad("dlr"))
			file.write("\n")

			i = 1
			for row in sorted(elem_subs, key=lambda x:x['id']):
				file.write(utils.int_pad(i))
				i += 1
				file.write(utils.string_pad(row['name'], direction="left"))
				file.write(utils.code_pad(row['obj_typ']))
				file.write(utils.int_pad(row['obj_id']))
				file.write(utils.exp_pad(row['frac']))
				file.write(utils.key_name_pad(None, text_if_null="0"))
				file.write("\n")



def updateLup(self, printreport=False):
	"""
	method up that prepares hru fraction updates acoording to lupdate field of catchment
	"""
	if len(settings.LanduseUpdate.date)==3:
		print("Preparing LUP")
		mgtproj=self.watershed.project.mgtproj ## management project object

		elem_subs = []
		lsu_eles = []
		cnt = self.watershed.HRUcount
		watershed_area = np.sum([cment.area + cment.externalarea for cment in self.watershed.catchments])
		for cment in self.watershed.catchments:
			if not cment.hasHRUs(): continue
			cmnetAreaExtFr = 1+cment.externalarea/cment.area

			if cment.lupupdate != {}:
## calculate existing landuse group fractions per catchment
				sum_existing_area={}
				for hru in cment.HRUs:
					if hru.landuse.code in mgtproj.data:
						lugroup=mgtproj.data[hru.landuse.code].luclass.upper()
						if not (lugroup in sum_existing_area):
							sum_existing_area[lugroup]=hru.effective_area
						else:
							sum_existing_area[lugroup]+=hru.effective_area
	## calculate new landuse group fractions
				new_area = {}
				for lug in sum_existing_area:
					new_area[lug] = sum_existing_area[lug]
				for lug in cment.lupupdate:
					if lug in new_area:## we cannot introduce landuses that does not exist in present catchment before landuse update
						luf=cment.lupupdate[lug]
						if len(luf)==2:
							areainmodel = sum_existing_area[lug]
							areabefore = luf[0]
							areaafter = luf[1]
							deltaA = areaafter-areabefore
							relativechange = deltaA/areabefore if areabefore>0.0 else 0.0
							if areainmodel>0.0:## we cannot introduce landuses that does not exist in present catchment before landuse update						
	## newarea - by relativechange									
								new_area[lug] = areainmodel*(1+relativechange)
								#deltaAinmodel = newarea - areainmodel

## normalize areas to fractions
				totareanew = sum([a for a in new_area.values()])
				totareaexisting= sum([a for a in sum_existing_area.values()])
				for lug in new_area:
					new_area[lug] = new_area[lug]/totareanew*totareaexisting
## warnings
				if abs(totareanew-totareaexisting)/totareaexisting>0.1:
				   	print("LUP warning for catchment ",cment.id)
# new hru areas
				new_hru_areas = {}
				for hru in cment.HRUs:
					hruid = hru.HRUnumWatershed
					hru_area = hru.effective_area
					if hru.landuse.code in mgtproj.data:
						lugroup=mgtproj.data[hru.landuse.code].luclass.upper()
						if lugroup in new_area:
							hru_area = new_area[lugroup]/sum_existing_area[lugroup]*hru.effective_area
					new_hru_areas[hruid] = hru_area

									
									
				print("Catchment id",cment.id)
				if printreport:
					k=set(sum_existing_area.keys()).union(list(cment.lupupdate.keys()))
					print("LUgroup\tOldFr\tNewFr\tUpdateFr")
					for i in sorted(k):
						print("{0}\t{1}\t{2}\t{3}".format(i,sum_existing_area.get(i),new_area.get(i),cment.lupupdate.get(i)))


				for hru in cment.HRUs:
					hruid = hru.HRUnumWatershed
					hru_name = "{name}{num}".format(name='hru', num=str(hruid).zfill(len(str(cnt))))
					hru_area = new_hru_areas[hruid]

					elem_sub = {
						'id': hruid,
						'name': hru_name,
						'rtu': cment.swat.rtu_id,
						'obj_typ': 'hru',
						'obj_id': hruid,
						'frac': hru_area / cment.area
					}
					elem_subs.append(elem_sub)

					lsu_ele = {
						'id': hruid,
						'name': hru_name,
						'obj_typ': 'hru',
						'obj_typ_no': hruid,
						'bsn_frac': hru_area*cmnetAreaExtFr / watershed_area,
						'sub_frac': hru_area / cment.area,
						'reg_frac': hru_area / cment.area,
						'ls_unit_def': cment.swat.rtu_id
					}
					lsu_eles.append(lsu_ele)


		scenario_name = getattr(settings.LanduseUpdate, "scenario_name", None) or 'lup'
		setupdirectory= os.path.dirname(self.dbFilePath())
		ls_unit_ele_filename = '{directory}\\ls_unit_{scen}.ele'.format(scen = scenario_name, directory = setupdirectory)
		rout_unit_ele_filename = '{directory}\\rout_unit_{scen}.ele'.format(scen=scenario_name, directory=setupdirectory)

		writeLsUnitEle(ls_unit_ele_filename, lsu_eles)
		writeRoutUnitEle(rout_unit_ele_filename, elem_subs)

		nameofupdate='lu_change_hru_fr_' + scenario_name

		d = datetime.datetime(*settings.LanduseUpdate.date)
		year=d.year
		jd=d.timetuple().tm_yday


		dtl_string = lup_dtl_template.format(scen=scenario_name, jd=jd, year=year)

		dtbl = D_table_dtl(r"scen_lu.dtl")
		dtbl.set_tables("project")
		lines_dtl = dtl_string.split("\n")
		_, dtl = dtbl.read_table(lines_dtl, 0)

		scenario_update_file = setupdirectory+'\\scen_dtl.upd'
		with open(scenario_update_file, 'w') as f:
			f.write("{filename}\n".format(filename=os.path.basename(scenario_update_file)))
			f.write("{num_dtls}\n".format(num_dtls=1))
			f.write("  max_hits  updatetype  dtblname\n")
			f.write("  {max_hits}  {updatetype} {dtblname}\n".format(max_hits=1,
																   updatetype="hru_fr_change", # see time_control.f90 line 234
																   dtblname=nameofupdate))


