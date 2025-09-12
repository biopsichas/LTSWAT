# -*- coding: utf-8 -*-
"""
Created on Thu May 22 14:40:39 2014
routines to deal with regionalization by hydrological regions
@author: Juris
"""
import os, sys
import settings
import PG_helper
import catchments
import pandas as pd
import numpy as np

def prepareCatchmentRegions():
	"""
	function prepares connection between catchments and hydrological regions
	"""
	DataFileName= getattr(settings,"DataFileHydroReg","None")
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {settings.regionFC}")
		PG_helper.copyData2Database(settings.regionFC[0],settings.regionFC[1],DataFileName[0],DataFileName[1])
	
	DataFileNameWshReg= getattr(settings,"DataFileWshReg","None")
	if DataFileNameWshReg is not None:
		print(f"Copy data from {DataFileNameWshReg} to {settings.tableWatershedRegion}")
		PG_helper.copyData2Database(settings.tableWatershedRegion[0],settings.tableWatershedRegion[1],DataFileNameWshReg[0],DataFileNameWshReg[1])
	print("Preparing catchment/hydrological region connections in {0}".format(settings.tableCatchmentRegion))
	#
	#ST_PointOnSurface - Returns a POINT guaranteed to intersect a surface.
	#
	#objectid region subregion code shape_length shape_area shape
	SQLtxt="""DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS
	WITH tbl1 AS (SELECT p1.{CatchID}, p2.{codeField}, 
	(ST_Dump(ST_Intersection(p1.shape, p2.shape,1))).geom as geom
		FROM {CatchShapeTBL} AS p1 LEFT OUTER JOIN {dataTBL} AS p2 
		ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape))),
		tbl2 AS (SELECT {CatchID}, {codeField}, ST_Area(geom) as area,
			ROW_NUMBER() OVER(PARTITION BY {CatchID} 
									ORDER BY ST_Area(geom) DESC) AS rn
		FROM tbl1)
	SELECT {CatchID}, {codeField} FROM tbl2 WHERE rn = 1;
	ALTER TABLE {resTBL} ADD COLUMN {rcField} varchar(20);
	--Query returned successfully in 57 secs 839 msec.
	""".format(
			resTBL = '"{0}".{1}'.format(settings.tableCatchmentRegion[0],settings.tableCatchmentRegion[1]),
			dataTBL='"{0}".{1}'.format(settings.regionFC[0],settings.regionFC[1]),
			codeField=settings.fieldname_RegionCode,
			rcField = settings.fieldname_RegionCodeWsh,
			CatchShapeTBL = '"{0}".{1}'.format(settings.CatchmentFile[0],settings.CatchmentFile[1]),
			CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	)
	engine = settings.pg_engine()
	PG_helper.executeSQL(SQLtxt,engine=engine)
	#	print "SHEIT TRUKST GEOTELPISKO OPERACIJU!!!!!!!!!!!!!!!!!!!!!!!!, kas nosaka wshCode"
	## determination of catchment hydrological region for watershed level (BSN)	coefficients
	## reading watershed/catchment table				
	proj = catchments.TProject()
	proj.readCatchmentInfo()
	wshs = {}
	for wsh in proj.watersheds:
		wshs[wsh] = None
	## determining summary areas of hydrological regions in each of the watersheds
	## by summing catchment areas				
	wshregarea = {}
	with engine.connect() as con:
		sqltxt='SELECT {2},{3} FROM "{0}".{1};'.format(
			settings.tableCatchmentRegion[0],settings.tableCatchmentRegion[1],
			settings.fieldname_RegionCode,settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
			)
		rs = con.execute(sqltxt)
		for row in rs:
			creg,cid = row
			#creg = row.getValue(settings.fieldname_RegionCode) ## catchment hydrological region
			#cid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]) ## catchment ID
			cment = proj.catchments[cid]
			ar = cment.area
			wsh = cment.watershed.id
			wsha = wshregarea.get((wsh, creg))
			if wsha == None:
				wshregarea[(wsh, creg)] = 0.0
			wshregarea[(wsh, creg)] += ar 
		## automatic selection selects hydrological region with the most are in the watershed		
		for wsh in wshs.keys():
			maxar = max(v for k,v in wshregarea.items() if k[0]==wsh)
			for k,v in wshregarea.items():
				if k[0] == wsh and v==maxar:
					wshs[wsh] = k[1]

	## read in watershed regions from  settings.tableWatershedRegion, it overrides automatic assigment
	with engine.connect() as con:
		sqltxt='SELECT {2},{3} FROM "{0}".{1};'.format(
			settings.tableWatershedRegion[0],settings.tableWatershedRegion[1],
			settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_W"],settings.fieldname_RegionCodeWsh
			)
		rs = con.execute(sqltxt)
		for row in rs:
			wsh,wshcode = row
			wshs[wsh] = wshcode
	
	## update wshCode of settings.tableCatchmentRegion with values in dict wshs
	with engine.connect() as con:
		sqltxt='SELECT {2} FROM "{0}".{1};'.format(
			settings.tableCatchmentRegion[0],settings.tableCatchmentRegion[1],
			settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
			)
		rs = con.execute(sqltxt)
		templ = 'UPDATE "{0}".{1} SET {2}={3} WHERE {4}={5}'.format(
			settings.tableCatchmentRegion[0],
			settings.tableCatchmentRegion[1],
			settings.fieldname_RegionCodeWsh,r"'{0}'",
			settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"], r"{1}"
			)
		updateList = []
		for row in rs:
			cid = row[0]
			cment = proj.catchments[cid]
			wsh = cment.watershed.id
			updateList.append(templ.format(wshs[wsh],cid));
		con.execute(";\n".join(updateList))
	if DataFileName is not None:
		print(f"Delete table {settings.regionFC}")
		PG_helper.DropTable(settings.regionFC, engine=engine)
	
	if DataFileNameWshReg is not None:
		print(f"Delete table {settings.tableWatershedRegion}")
		PG_helper.DropTable(settings.tableWatershedRegion, engine=engine)
	engine=None
	overrideRegionalCodes()
	print("catchment/hydrological region connections are repared")

def overrideRegionalCodes():
	regionalization_override_txt = getattr(settings,"regionalization_override",None)
	if regionalization_override_txt is not None:
		engine = settings.pg_engine()
		df = pd.read_csv(regionalization_override_txt,sep="\t")
		for row in df.itertuples():
			PG_helper.executeSQL(
				"UPDATE {resTBL} SET code = '{rcode}', wshcode = '{rwcode}' WHERE catchmentid={cmentid};".format(
					resTBL=PG_helper.getCompleteTableName(settings.tableCatchmentRegion),
					cmentid=row.catchmentid,
					rcode=row.regionalcode,
					rwcode=row.regionalwatershedcode), engine)
		engine = None

def readRegionalCodes(self):
	"""
	this function of catchments.Tproject reads regional codes
	"""
	engine = settings.pg_engine()
	SQLtxt="SELECT {fields} FROM {TBL};".format(
		TBL=PG_helper.getCompleteTableName(settings.tableCatchmentRegion),
		fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
				settings.fieldname_RegionCode,
				settings.fieldname_RegionCodeWsh]) )
	with engine.connect() as con:
		rs = con.execute(SQLtxt)
		for row in rs:
			cid,rc,rcw = row
			c = self.catchments.get(cid)
			if c is not None:
				c.regionalCode=rc
				c.regionalWatershedCode = rcw
	engine = None
	
def isBasinCoef(table, coefficient):
	return table in ['parameters_bsn', 'codes_bsn']
def isBasinCoefVec(table, coefficient):
	return np.in1d(table,['parameters_bsn', 'codes_bsn'])

def readCoefficients(self):
	"""
	function of catchments.TProject that reads model coefficients and assigns them to catchments
	Coefficients can be located in the following:
	1. settings.defaultCoefficients
	2. settings.REGIONALCOEFFICIENT_TABLE
	3. settings.CATCHMENTCOEFFICIENT_TABLE
	"""
	import time
	t1=time.time()
	try:
		df_regional = pd.read_excel(settings.REGIONALCOEFFICIENT_TABLE[0], sheet_name=settings.REGIONALCOEFFICIENT_TABLE[1])
		if 'enabled' in df_regional.columns:
			df_regional=df_regional[df_regional['enabled']!=0]
		print('Regional coefficients from ',settings.REGIONALCOEFFICIENT_TABLE)
	except:
		df_regional = None
		print('Warning regional coefficients does not exist ',settings.REGIONALCOEFFICIENT_TABLE)

	try:
		df_catchmentcoefs = pd.read_excel(settings.CATCHMENTCOEFFICIENT_TABLE["ValueTable"][0],
										   sheet_name=settings.CATCHMENTCOEFFICIENT_TABLE["ValueTable"][1])
		if 'enabled' in df_catchmentcoefs.columns:
			df_catchmentcoefs=df_catchmentcoefs[df_catchmentcoefs['enabled']!=0]
		df_catchmentgroups = pd.read_excel(settings.CATCHMENTCOEFFICIENT_TABLE["GroupTable"][0],
										  sheet_name=settings.CATCHMENTCOEFFICIENT_TABLE["GroupTable"][1])

		df_catchmentcoefs = df_catchmentgroups.merge(df_catchmentcoefs, left_on='catchmentGroupID', right_on='catchmentGroupID')
		print('Catchment coefficients from ', settings.CATCHMENTCOEFFICIENT_TABLE)
	except:
		df_catchmentcoefs=None
		print('Warning! Catchment coefficients does not exist ', settings.CATCHMENTCOEFFICIENT_TABLE)

# avoiding multiple iterrows later
	if df_regional is not None:
		regional_c_1 = []
		for r in df_regional[~isBasinCoefVec(df_regional['table'],df_regional['coefficient'])].itertuples(index=False):
			#table, coefficient, type = r['table'], r['coefficient'], r['type']
			regional_c_1.append(r._asdict())
		regional_c_2 = []
		for r in df_regional[isBasinCoefVec(df_regional['table'], df_regional['coefficient'])].itertuples(index=False):
			# table, coefficient, type = r['table'], r['coefficient'], r['type']
			regional_c_2.append(r._asdict())
	if df_catchmentcoefs is not None:
		ccoef_1 = {}
		df = df_catchmentcoefs[~isBasinCoefVec(df_catchmentcoefs['table'],df_catchmentcoefs['coefficient'])]
		for r in df.itertuples(index=False):
			r = r._asdict()
			if r['catchmentID'] not in ccoef_1:
				ccoef_1[r['catchmentID']]=[]
			ccoef_1[r['catchmentID']].append(r)
		ccoef_2 = {}
		df = df_catchmentcoefs[isBasinCoefVec(df_catchmentcoefs['table'],df_catchmentcoefs['coefficient'])]
		for r in df.itertuples(index=False):
			r = r._asdict()
			if r['catchmentID'] not in ccoef_2:
				ccoef_2[r['catchmentID']]=[]
			ccoef_2[r['catchmentID']].append(r)
	for wID, wshed in self.watersheds.items():
		cment_c_data = {}
		for cment in wshed.catchments:
			cment_c_data[cment.id]=[]
		# coefficients from settings.defaultCoefficients
			if hasattr(settings, 'defaultCoefficients'):
				for type, table, coefficient, value in settings.defaultCoefficients:
					if not isBasinCoef(table, coefficient):
						cment_c_data[cment.id].append((table, coefficient, type, value))
		# coefficients from regionalCoefficients
		if df_regional is not None:
			for r in regional_c_1:
			#for i, r in df_regional[~isBasinCoefVec(df_regional['table'],df_regional['coefficient'])].iterrows():
				table, coefficient, type = r['table'], r['coefficient'], r['type']
				for cment in wshed.catchments:
					rcode = cment.regionalCode
					value = r[rcode]
					cment_c_data[cment.id].append((table, coefficient, type, value))
		# per catchment coefficients
		if df_catchmentcoefs is not None:
			for cment in wshed.catchments:
				l = ccoef_1.get(cment.id, None)
				if l is not None:
					for r in l:
						table, coefficient, type, value = r['table'], r['coefficient'], r['type'], r['value']
						cment_c_data[cment.id].append((table, coefficient, type, value))
		for cment in wshed.catchments:
			cment.coefficients=pd.DataFrame(columns=['table','coefficient','type','value'], data = cment_c_data[cment.id])


		# reading watershed level coef
		wshdata = []
		# coefficients from settings.defaultCoefficients
		if hasattr(settings, 'defaultCoefficients'):
			for type, table, coefficient, value in settings.defaultCoefficients:
				if isBasinCoef(table, coefficient):
					wshdata.append((table, coefficient, type, value))
		# coefficients from regionalCoefficients
		if df_regional is not None:
			for r in regional_c_2:
				table, coefficient, type = r['table'], r['coefficient'], r['type']
				# all catchments should have same regionalWatershedCode therefore take from the last
				rcode = cment.regionalWatershedCode
				value = r[rcode]
				wshdata.append((table, coefficient, type, value))
		if df_catchmentcoefs is not None:
			rows = {}
			for cment in wshed.catchments:
				l = ccoef_2.get(cment.id, None)
				if l is not None:
					for r in l:
						table, coefficient, type, value = r['table'], r['coefficient'], r['type'], r['value']
						rowid = (table, coefficient, type)
						if rowid not in rows:
							rows[rowid] = value
			for rowid, value in rows.items():
				table, coefficient, type, value = rowid[0], rowid[1], rowid[2], value
				wshdata.append((table, coefficient, type, value))
		wshed.coefficients=pd.DataFrame(columns=['table','coefficient','type','value'], data=wshdata)

	print('TTE,', time.time()-t1)

# def updateRegionalCoefficients(self):
# 	"""
# 	function of mdbSetup.TmdbSetup that updates SWAT coefficients based on catchment region code from table settings.REGIONALCOEFFICIENT_TABLE
# 	"""
# 	if os.path.exists(settings.REGIONALCOEFFICIENT_TABLE["DB"]):
# 		print("Updating regional coefficient values")	
# 		coefDB=MDBconnection(settings.REGIONALCOEFFICIENT_TABLE["DB"])		
# 		regionfields=coefDB.fetchTableFieldnames(settings.REGIONALCOEFFICIENT_TABLE["Table"])
# 		coefDB.RunSQL('select * from {table}'.format(table=settings.REGIONALCOEFFICIENT_TABLE["Table"]),commit=False)
# 		rows=coefDB.fetchDictall()
# 		for cment in self.watershed.catchments:
# #			print cment.id
# 			for row in rows:
# #				print row
# 				ttype = SWATdefs.ArcSWATTables.get(row["TABLE"].lower())
# 				if ttype != None:
# 					ttype = ttype.upper()
# 					if row["TYPE"] in ["V","R"]:
# 						rcode = cment.regionalCode.upper() if ttype != 'BSN' else cment.regionalWatershedCode.upper()   # for watershed level tables (bsn) using watershed regionalzation for catchment and hru level tables use catchment regionalization
# 	#					print row["TABLE"], row["COEFFICIENT"], ttype, rcode
# 						if rcode in regionfields:
# 							v=row[rcode]
# 	#						print v
# 		#					print cment.id,cment.regionalCode,row["COEFFICIENT"],v
# 							if v!=None:
# 								coefDef = [row["TYPE"],row["TABLE"],row["COEFFICIENT"],"","",v]
# 								if ttype != "BSN":
# 									coefDef.append(cment.localsubbasinnr)
# 								self.ChangeCoefficient(coefDef, commit=False)
# 				else:
# 					print("WARNING invalid coefficient table name:", row["TABLE"])
# 		self.MDBconnection.connection.commit()				
# 		coefDB.disconnect()
# 	else:
# 		print("WARNING: regional coefficient table ",settings.REGIONALCOEFFICIENT_TABLE["DB"]+"/"+settings.REGIONALCOEFFICIENT_TABLE["Table"], "does not exist!")
# def updateCoefficientsByCatchment(self):
# 	"""
# 	function of mdbSetup.TmdbSetup that updates SWAT coefficients based on catchment region code from table settings.REGIONALCOEFFICIENT_TABLE
# 	"""
# 	if os.path.exists(settings.CATCHMENTCOEFFICIENT_TABLE["DB"]):
# 		cidlist = {}
# 		for cment in self.watershed.catchments:
# 			cidlist[cment.id] = cment.localsubbasinnr
# 		if len(cidlist)>0:	
# 			print("Updating coefficient values by catchments")	
# 			coefDB=MDBconnection(settings.CATCHMENTCOEFFICIENT_TABLE["DB"])		
# 			sql = "SELECT catchmentID, type, table, coefficient, value from {tablevalues} inner join {tablegroups} on {tablevalues}.catchmentGroupID={tablegroups}.catchmentGroupID where catchmentID in ({catchmentidlist})".format(
# 			tablevalues=settings.CATCHMENTCOEFFICIENT_TABLE["ValueTable"], tablegroups=settings.CATCHMENTCOEFFICIENT_TABLE["GroupTable"],
# 			catchmentidlist = ",".join([str(v) for v in cidlist.keys()]))
# 			coefDB.RunSQL(sql, commit=False)
# 			rows=coefDB.fetchDictall()
# 			for row in rows:
# 				cid = row["CATCHMENTID"]
# 				ttype = SWATdefs.ArcSWATTables.get(row["TABLE"].lower())
# 				ttype = ttype.upper()
# 				if ttype != None and ttype != '' and ttype != 'BSN':
# 					if row["TYPE"] in ["V","R"]:
# 						v=row["VALUE"]
# 						if v!=None:
# 							coefDef = [row["TYPE"],row["TABLE"],row["COEFFICIENT"],"","",v, cidlist[cid]]
# 							self.ChangeCoefficient(coefDef, commit=False)
# 				else:
# 					print("WARNING invalid coefficient table name:", row["TABLE"])
# 			self.MDBconnection.connection.commit()				
# 			coefDB.disconnect()
# 	else:
# 		print("WARNING: regional coefficient table ",settings.REGIONALCOEFFICIENT_TABLE["DB"]+"/"+settings.REGIONALCOEFFICIENT_TABLE["Table"], "does not exist!")

def calculateCatchmentTotalAreaByRegion(self):
	"""
	method of TProject self object of type TProject 
	calculate total watershed area of catchments (water transfer coefficients will transfer area according to given multipliers)
	grouped by hydrological region
	"""
	result = {} ## result is the dict by catchment ID	
	for cment in self.catchments.values():
		result[cment.id] = ({}, {})
		
	def AppendArea(cment,a, origin):
		if origin != None:
			if origin.regionalCode not in result[cment.id][0]:
				result[cment.id][0][origin.regionalCode] = 0.0
			result[cment.id][0][origin.regionalCode]+=a
			if origin.regionalWatershedCode not in result[cment.id][1]:
				result[cment.id][1][origin.regionalWatershedCode] = 0.0
			result[cment.id][1][origin.regionalWatershedCode]+=a
		else:
			if 'TRANSB' not in result[cment.id][0]:
				result[cment.id][0]['TRANSB'] = 0.0
			if 'TRANSB' not in result[cment.id][1]:
				result[cment.id][1]['TRANSB'] = 0.0
			result[cment.id][0]['TRANSB']+=a
			result[cment.id][1]['TRANSB']+=a
		cto=cment.catchmentTo()
		if cto!=None:
			AppendArea(cto,a, origin) ## recurse to receiving catchment
		elif cment.segment.outletTo!=None:
			for wt in cment.segment.outletTo.transfersto:
				AppendArea(wt.segmentTo.catchment,a*wt.multiplier, origin) # recurse to transfers through inlets according to given multipliers
		

	for cment in self.catchments.values():
		a=cment.area+cment.externalarea  ## area of this catchment and its external area
		AppendArea(cment,a, cment)	## recursively propagate area downstream					
		for inl in cment.segment.externalinlets:
			a=inl.externalarea ## area of external inlets
			AppendArea(cment,a, None)
	return result
	
def printcatchmentregions(project):	
	regionstat = calculateCatchmentTotalAreaByRegion(project)
	regions = set()
	for k in regionstat:
		for code in regionstat[k][0]:
			regions.add(code)
		for code in regionstat[k][1]:
			regions.add(code)
	print("---------BY CMENT-----------------")
	print("CATCHMENTID\t"+"\t".join([code for code in sorted(regions)]))
	for k in sorted(regionstat):
		l = []
		for code in sorted(regions):
			v = regionstat[k][0].get(code)
			l.append (str(v) if v!=None else "")
		print(k, "\t", "\t".join(l))
	print("-----------BY WSH---------------")
	print("CATCHMENTID\t"+"\t".join([code for code in sorted(regions)]))
	for k in sorted(regionstat):
		l = []
		for code in sorted(regions):
			v = regionstat[k][1].get(code)
			l.append (str(v) if v!=None else "")
		print(k, "\t", "\t".join(l))
	print("---------BY CMENT-----------------")
	print("CATCHMENTID\tDEP")
	for k in sorted(regionstat):
		l = []
		for code in sorted(regions):
			v = regionstat[k][0].get(code)
			if v !=None:
				l.append(code)
		print(k, "\t", ",".join(l))
	print("---------BY WSH anc cment-----------------")
	print("CATCHMENTID\tDEP")
	for k in sorted(regionstat):
		l = set()
		for code in sorted(regions):
			v1 = regionstat[k][0].get(code)
			if v1 !=None:
				l.add(code)
			v2 = regionstat[k][1].get(code)
			if v2 !=None:
				l.add(code)
		print(k, "\t", ",".join(sorted(l)))
