# -*- coding: utf-8 -*-
"""
Created on Mon Sep 08 13:39:00 2014

@author: Juris
"""
import settings
import os, datetime
import common
import read_output
from read_output import OutputTypes
import calibration
import pandas as pd
import numpy
import numpy as np
import sqliteSetup

sub_WB_substances = ["PREC","SNOMELT","PET","ET",
					  "SURQ","GW_Q",
					 "LATQ","TILEQ","WYLD",
					 "NSURQ","GWNO3","LATNO3","TNO3",
					 "NMIN_YLD",
					 "ORGN",
					 "TOTN_YLD",
					 "SOLP", "SEDP", "PMIN_YLD",
					 "ORGP",
					 "TOTP_YLD",
					 "CNMIN_a", "CNTOT_a", "CPMIN_a", "CPTOT_a"
					]
sub_WB_callback = [
  lambda a:a[('ls_wb','precip')],lambda a:a[('ls_wb','snomlt')], lambda a:a[('ls_wb','pet')], lambda a:a[('ls_wb','et')],
  lambda a:a[('ls_wb','surq_gen')], lambda a:a[('aquifer','flo')],
  lambda a:a[('ls_wb','latq')], lambda a:a[('ls_wb','qtile')], lambda a:a[('ls_wb','wateryld')]+a[('aquifer','flo')],
  lambda a:a[('ls_ls','surqno3')], lambda a:a[('aquifer','no3gw')], lambda a:a[('ls_ls','lat3no3')], lambda a:a[('ls_ls','tileno3')],
  lambda a:0.0,
  lambda a:a[('ls_ls','sedorgn')],
  lambda a:0.0,
  lambda a:a[('ls_ls','surqsolp')], lambda a:0.0, lambda a:0.0,
  lambda a:a[('ls_ls','sedorgp')],
  lambda a:0.0,
  lambda a:0.0,
  lambda a:0.0,
  lambda a:0.0,
  lambda a:0.0
]


def copy_all_CaseSubDirs(destFolder, srcFolder=r"e:\SWAT\swat_lt\Projects\Setup_2020_coarse\Watersheds",CaseSubDir="v_calibration_2022_jul_4_PAIC9"):
	import os,shutil
	for subdir, dirs, files in os.walk(srcFolder):
		#print(subdir, dirs[0])
		for dirn in dirs: 
			for subdir1, dirs1, files1 in os.walk(subdir+f"\\{dirn}"):
				#print(subdir1, dirs1[0])
				for dirn1 in dirs1:
					if os.path.exists(subdir1+f"\\{dirn1}\\{CaseSubDir}"):
						src = subdir1+f"\\{dirn1}\\{CaseSubDir}"
						dst = destFolder+f"\\{dirn}\\{dirn1}\\{CaseSubDir}"
						if not os.path.exists(dst):
							#print(f"Creating directory : {dst}")
							os.makedirs(dst)
						#print( f"FROM: {src}")
						#print( f"To: {dst}")                    
						shutil.copytree(src, dst, symlinks=False, ignore=None, ignore_dangling_symlinks=True, dirs_exist_ok=True)
						#shutil.copyfile(src, dst)
						print(f"copy to: {dst}",end="\r")


def getReservoirIdMap(wshed):
	resid = 1
	# reservoir local numbers
	resmap = {}
	for cment in wshed.catchments:
		# if cment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir: continue
		# if not cment.hasReservoir(): continue
		if not sqliteSetup.CatchmentSetup.hasSWATReserv(cment): continue
		resmap[cment.localsubbasinnr] = resid
		resid = resid + 1
	return resmap

def subWbCallback(dfin):
	dfout = pd.DataFrame(index=dfin.index)
	for id, func in zip(sub_WB_substances, sub_WB_callback):
		dfout[id]=func(dfin)
	dfout["NMIN_YLD"]=dfin[('ls_ls','surqno3')]+dfin[('aquifer','no3gw')]+dfin[('ls_ls','lat3no3')]+dfin[('ls_ls','tileno3')]
	dfout["TOTN_YLD"]=dfout["NMIN_YLD"]+dfout["ORGN"]
	dfout["PMIN_YLD"] =dfin[('ls_ls','surqsolp')]+0.0
	dfout["TOTP_YLD"]=dfout["PMIN_YLD"]+dfout["ORGP"]
	dfout["CNMIN_a"]=np.where(dfout['WYLD']>0.0,dfout["NMIN_YLD"]/dfout['WYLD']*100.0, np.nan)
	dfout["CNTOT_a"] = np.where(dfout['WYLD'] > 0.0, dfout["TOTN_YLD"] / dfout['WYLD'] * 100.0, np.nan)
	dfout["CPMIN_a"]=np.where(dfout['WYLD']>0.0,dfout["PMIN_YLD"]/dfout['WYLD']*100.0, np.nan)
	dfout["CPTOT_a"] = np.where(dfout['WYLD'] > 0.0, dfout["TOTP_YLD"] / dfout['WYLD'] * 100.0, np.nan)
	return dfout

def prepare_sub_waterbalance(project, watershednamelist = [],  callbacks = subWbCallback):
	"""
	prepares per catchment calculated water balance components
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	txtFileName - name of output text file
	featureClass - name of output feature class 
	"""
	substances = sub_WB_substances
	average_WB = {}
	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("					 WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			subdata = read_output.read_multiple(settings.setupsDir + wshed.ProjectName() + "/"+settings.defaultCaseSubDir,
						[OutputTypes.ls_wb,OutputTypes.ls_ls,OutputTypes.aquifer],
											substance_pars=callbacks)
			if subdata is not None:
				for cment in wshed.catchments:
					for subst in substances:
						col = subdata[(cment.localsubbasinnr, subst)]
						average_WB[(cment.id,subst)] = col.mean()

	average_WB=pd.DataFrame(index=average_WB.keys(), data=average_WB.values()).unstack(level=1)[0]
	average_WB.index.name='catchmentid'
	return average_WB

def prepare_reach_concentrations(project, watershednamelist = [], txtFileName = "", featureClass = "", callbacks_rch = calibration.model_reach_pars, callbacks_rsv = calibration.model_res_pars, startdate = None, enddate = None, rch_rsv_separately = True):
	"""
	prepares per catchment calculated concentrations in rivers
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	txtFileName - name of output text file
	featureClass - name of output feature class 
	"""
	substances = list(zip(*callbacks_rch))[0]
	
	average_WB = {}

	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("					 WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			resmap = getReservoirIdMap(wshed)
			if os.path.exists(settings.setupsDir + wshed.ProjectName() + "/"
											  + settings.defaultCaseSubDir + "/" + "channel_sd_day.txt"):
				print("Reading channel_sd_day.txt")
				rchdata = read_output.read_output(settings.setupsDir + wshed.ProjectName() + "/"
												  + settings.defaultCaseSubDir + "/" + "channel_sd_day.txt",
												  callbacks_rch, startdate=startdate, enddate=enddate)
			else:
				rchdata = None
#			rchdata.saveToFile("u:\\Grupas\\AAA\\Lietuva2014\\Setup\\results\\__test__conc.txt", True, True)
														
			if len(resmap) > 0: ## read output.rsv only if we have at least one reservoir
				print("Reading output.rsv")
				rsvdata = read_output.read_output(settings.setupsDir + wshed.ProjectName() + "/"
												  + settings.defaultCaseSubDir + "/" + "reservoir_day.txt",
												  callbacks_rsv, startdate=startdate, enddate=enddate)
			else:
				rsvdata = None
			for cment in wshed.catchments:
				rsvnr = resmap.get(cment.localsubbasinnr, None)
				for subst in substances:
					if rchdata is not None and (cment.localsubbasinnr, subst) in rchdata.columns:
						col = rchdata[(cment.localsubbasinnr, subst)]
						average_WB[(cment.id, 'rch', subst)] = col.mean()
						average_WB[(cment.id, 'tot', subst)] = average_WB[(cment.id, 'rch', subst)]
					if rsvnr is not None:
						if rsvdata is not None and (rsvnr, subst) in rsvdata.columns:
							col = rsvdata[(rsvnr, subst)]
							average_WB[(cment.id, 'rsv', subst)] = col.mean()
							average_WB[(cment.id, 'tot', subst)] = average_WB[(cment.id, 'rsv', subst)]
	average_WB = pd.DataFrame(index=average_WB.keys(), data=average_WB.values())
	average_WB =average_WB.unstack(level=1)[0]

	return average_WB
	
def export_daily_output(project, watershednamelist = [], outputFile = "",  callbacks_rch = calibration.model_reach_pars, callbacks_rsv = calibration.model_res_pars, startdate = None, enddate = None, rch_rsv_separately = False):
	"""
	output daily values of calculated parameters
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	outputFile - output file
	"""
	if outputFile == "":
		return
	directory = os.path.split(outputFile)[0]
	if not os.path.exists(directory):
		os.makedirs(directory)
	fff = open(outputFile, "w")	
	substances = list(zip(*callbacks_rch)[0])
	fff.write("CatchmentID\tDate\t"+"\t".join(substances)+"\n")
	
	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("					 WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			resmap = calibration.rsv_num_from_fig(settings.setupsDir + wshed.ProjectName() + "/"
												  + settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" +"fig.fig")
			rsvmap = []
			for cment in wshed.catchments:
				if cment.localsubbasinnr in resmap:
					rsvmap.append(resmap[cment.localsubbasinnr])
				else:
					rsvmap.append(None)
			print("Reading output.rch")
			rchdata = calibration.read_output_daily(settings.setupsDir + wshed.ProjectName() + "/"
														+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" + "output.rch",
														callbacks_rch, startdate=startdate, enddate=enddate)
#			rchdata.saveToFile("u:\\Grupas\\AAA\\Lietuva2014\\Setup\\results\\__test__conc.txt", True, True)
														
			if len(resmap) > 0: ## read output.rsv only if we have at least one reservoir
				print("Reading output.rsv")
				rsvdata = calibration.read_output_daily(settings.setupsDir + wshed.ProjectName() + "/"
														+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" + "output.rsv",
														callbacks_rsv, startdate=startdate, enddate=enddate)
			else:
				rsvdata = None
			datesrch = rchdata.getCol("Date")
			if rsvdata != None:
				datesrsv = rsvdata.getCol("Date")
			else:
				datesrsv = None
				
			for cment in wshed.catchments:
				rsvnr = rsvmap[cment.localsubbasinnr-1]
				columns = []
				if rsvnr != None:
					dates = datesrsv
				else:
					dates = datesrch
				for subst in substances:
					colrch = rchdata.getCol((cment.localsubbasinnr, subst))
					col = colrch
					colrsv = None
					if rsvnr != None:
						colrsv = rsvdata.getCol((rsvnr, subst))
					if colrsv != None:
						col = colrsv
					columns.append(col)	
				for i in range(len(dates.Data)):
					d = dates.Data[i]
					row = str(cment.id)+"\t"+d.strftime("%Y/%m/%d")+"\t"+"\t".join("{0:.3f}".format(c.Data[i]) if c.Data[i]!=None else "" for c in columns)+"\n"
					fff.write(row)	
	fff.close()					
		
#	return average_WB			
def catchment_parameters(project, watershednamelist = [], txtFileName = "", featureClass = ""):
	"""
	prepares per catchment parameters of setup:
	totalarea,...
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	txtFileName - name of output text file - not yet implemented
	featureClass - name of output feature class 
	"""		
	if featureClass != "":
		print("Preparing catchment info in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		gdbtools.AddField(featureClass, "CATCHMENTID", "LONG")
		gdbtools.AddField(featureClass, "TOTALAREA", "DOUBLE")
		arcpy.DeleteRows_management(featureClass)	
		rows = arcpy.InsertCursor(featureClass)
		for cid, cment in project.catchments.items():
			row = rows.newRow()
			row.CATCHMENTID = cid
			row.TOTALAREA = cment.totalarea
			rows.insertRow(row)
		del rows	
def HRU_parameters(project, watershednamelist = [], txtFileName = "", featureClass = ""):
	"""
	exports hru landuse, soil, slopeclass, area
	:param project: catchments.TProject object, project together with HRUs should be loaded before calling this function
	:param watershednamelist: list of watershed names in "Basin/Watershed" format, if [] then all watersheds
	:param txtFileName: text file where information will be output, if blank then no text file produced
	:param featureClass: arcmap feature class where information will be output, if blank then no arcmap feature class produced
	:return: info in dict by HRU.id
	"""
	hruinfo = {}
	for wsh in project.watersheds.values():
		if (watershednamelist==[]) or wsh.ProjectName().upper() in watershednamelist:
			for cment in wsh.catchments:
				for hru in cment.HRUs:
					mgtdata = hru.getcropmanagementEntry()
					luclass = mgtdata.luclass
					hruinfo[hru.id]=[hru.landuse.code, luclass, hru.soil.code, hru.slopeclass, hru.area,  hru.area / hru.catchment.totHRUArea * hru.catchment.area]
	if txtFileName != "":
		f = open(txtFileName,"w")
		f.write("HRUID\tlanduse\tluclass\tsoil\tslopeclass\tOrigArea\tmodelarea\n")
		for hruid, info in hruinfo.items():
			f.write("{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}\n".format(hruid, info[0], info[1], info[2], info[3], info[4],  info[5]))
		f.close()
	if featureClass != "":
		gdbtools.CreateTable(featureClass)
		gdbtools.AddField(featureClass, "HRUID", "LONG")
		gdbtools.AddField(featureClass, "LANDUSE", "TEXT")
		gdbtools.AddField(featureClass, "LUCLASS", "TEXT")
		gdbtools.AddField(featureClass, "SOIL", "TEXT")
		gdbtools.AddField(featureClass, "SLOPECLASS", "LONG")
		gdbtools.AddField(featureClass, "OrigArea", "DOUBLE")
		gdbtools.AddField(featureClass, "ModelArea", "DOUBLE")
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)
		for hruid, info in hruinfo.items():
			row = rows.newRow()
			row.HRUID = hruid
			row.LANDUSE = info[0]
			row.LUCLASS = info[1]
			row.SOIL = info[2]
			row.SLOPECLASS = info[3]
			row.OrigArea = info[4]
			row.ModelArea = info[4]
			rows.insertRow(row)
	return hruinfo


hru_WB_substances = ["WYLD",
"NSURQ","NLATQ","NO3GW","TNO3", "ORGN", "NMIN", "NTOTAL",
"SEDP","SOLP","P_GW","ORGP","PMIN","PTOTAL",
"YLD"]
hru_WB_callback = [
  lambda a:a[6], 
  lambda a:a[10], lambda a:a[11], lambda a:a[12], lambda a:a[16], lambda a:a[7],
  lambda a:a[10]+a[11]+a[12]+a[16],lambda a:a[10]+a[11]+a[12]+a[16]+a[7],
  lambda a:a[9], lambda a:a[13], lambda a:a[14], lambda a:a[8],
  lambda a:a[9]+a[13]+a[14], lambda a:a[9]+a[13]+a[14]+a[8],
  lambda a:a[15] 
		]
hru_WB_pars = list(zip(hru_WB_substances, hru_WB_callback))	
def prepare_hru_loads(project, watershednamelist = [], txtFileName = "", featureClass = "", callbacks = hru_WB_pars, returnloads = False, yearly = True, startdate = None, enddate = None):
	"""
	prepares per hru loads [of nitrogen]
	yearly output of loads (IRPINT=2) should be calculated, output.hru should contain: 
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	txtFileName - name of output text file
	featureClass - name of output feature class 
	returnloads - whether to return hru loads from function
	"""
	offs = -1 if yearly and enddate is None else None
	substances = list(zip(*callbacks)[0])
	if txtFileName != "":
		print("Preparing hru loads in:" + txtFileName)
		ftxt = open(txtFileName,"w")
		header = ["HRUID"] + substances
		ftxt.write("\t".join(header)+"\n")	;
	if featureClass != "":
		print("Preparing hru loads in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		gdbtools.AddField(featureClass, "HRUID", "LONG")
		for subst in substances:
			gdbtools.AddField(featureClass, subst, "DOUBLE")
		arcpy.DeleteRows_management(featureClass)	
		rows = arcpy.InsertCursor(featureClass)
	hruloads = {}	
	for wID, wshed in project.watersheds.items():
		average_WB = {}
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("					 WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			hrudata = calibration.read_output_daily(settings.setupsDir + wshed.ProjectName() + "/"
										+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" + "output.hru",
										callbacks, iprint=2 if yearly else 1, startdate=startdate, enddate=enddate)
			print("File:",settings.setupsDir + wshed.ProjectName() + "/"+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" + "output.hru" + " loaded.")																																		
			for cment in wshed.catchments:
				for hru in cment.HRUs:
					average_WB[hru.id] = {}
					for subst in substances:
						col = hrudata.getCol((hru.HRUnumWatershed, subst))
## here subtract 1 element because yearly output (IPRINT) gives annual summary after the last year
						average_WB[hru.id][subst] = numpy.average([f for f in col.Data[:offs] if f != None])
		if returnloads:
			hruloads.update(average_WB)
		if txtFileName != "":
			for cid in sorted(average_WB):
				lineitems = [str(cid)] + [str(average_WB[cid][subst]) for subst in substances]
				ftxt.write("\t".join(lineitems)+"\n")	;
		if featureClass != "":
			for cid in sorted(average_WB):
#				hru = project.HRUs[cid]
#				mgtproj = hru.cropmanagement if hru.cropmanagement!=None else project.mgtproj
#				mgtdata = mgtproj.data[hru.landuse.code]
#				groupcode = mgtdata.luclass.upper()
#				print cid,hru.id,hru.landuse.code, groupcode,settings.agriculturalgroups
#				if groupcode in settings.agriculturalgroups:
				v = dict([("HRUID",cid)] + [(subst,average_WB[cid][subst]) for subst in substances])
#					print v
				row = rows.newRow()
				for fname, fvalue in v.items():
					try:
						row.setValue(fname, fvalue)
					except:
						pass	
				rows.insertRow(row)

	if txtFileName != "":
		ftxt.close()	
	if featureClass != "":
		del rows	
	return hruloads	
def extract_aveannual_outputstd(project, watershednamelist = [], variables =[], txtFileName = "", featureClass = "", callbacks_rch = calibration.model_reach_pars, callbacks_rsv = calibration.model_res_pars, startdate = None, enddate = None, rch_rsv_separately = True):
	"""
	extracts AVE ANNUAL BASIN VALUES from output.std files of watersheds
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	variables - list of variables (UPPERCASE!) according to output.std names with spaces replaced by _ if [] then all
	txtFileName - name of output text file
	featureClass - name of output feature class 
	"""
	import re
	fieldnames = [fn.replace(" ","_").replace("(","").replace(")","").upper() for fn in variables]
	values = {}
	fields = []
	firstwsh = True
	for wshed in project.watersheds.values():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("					 WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			outputstd = settings.setupsDir + wshed.ProjectName() + "/"+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" +"output.std"
			f = file(outputstd, "r")
			line = next(f, None)
			values[wshed.id]={}
			while line!=None:
				#	print line
				if "AVE ANNUAL BASIN VALUES" in line:
					break
				line = next(f, None)
			
			while line!=None:
				if "= " in line:
					b = line.split("= ")
					name = b[0].strip().replace(" ","_").replace("(","").replace(")","")
					if variables == [] or name.upper() in fieldnames: 
						valstr = b[1].strip()
						c=re.match("-?\d+\.\d+",valstr)
						value = str(c.group())
						values[wshed.id][name]=value					
						if firstwsh:
							fields.append(name)
				line = next(f, None)
			f.close()	
			firstwsh = False	
	
	if txtFileName != "":
		print("Preparing ave annual values in:" + txtFileName)
		ftxt = open(txtFileName,"w")
		header = ["WATERSHEDID"] + fields
		ftxt.write("\t".join(header)+"\n")	;
		for wid in sorted(values):
			lineitems = [str(wid)] 
			lineitems += [str(values[wid][fn]) for fn in fields]
			ftxt.write("\t".join(lineitems)+"\n")	;
		ftxt.close()	
	if featureClass != "":
		arcpy.Delete_management(featureClass)
		print("Preparing ave annual values in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		gdbtools.AddField(featureClass, "WATERSHEDID", "LONG")
		for fn in fields:
			gdbtools.AddField(featureClass, fn, "DOUBLE")
		arcpy.DeleteRows_management(featureClass)	
		rows = arcpy.InsertCursor(featureClass)
		for wid in sorted(values):
			v = [("WATERSHEDID",wid)] 
			v+= [(fn, values[wid][fn]) for fn in fields]
			v = dict(v)
			row = rows.newRow()
			for fname, fvalue in v.items():
				try:
					row.setValue(fname, fvalue)
				except:
					pass	
			rows.insertRow(row)
		del rows	

def read_pointsourcefile(filename, substance_pars, startdate = None, enddate = None, datatype = 'daily'):
	"""
	reads file *.dat of SWAT  into tableofcolumn.TTable() object
	substance_pars is list of tuples of length 2 
	each tuples first item is substance name, second is lambda function working on a array of values corresponding to one row of output.* file
	startdate, enddate -  	
	datatype is either 'daily', 'monthly', 'yearly'
	""" 
	rchdata = tableofcolumn.TTable()
	rchdata.addColumn(datatype=datetime, name="Date")
	if os.path.exists(filename):
		f = open(filename, "r")
		for i in range(6): ## skip first 6 lines
			next(f)		
			
#		dt = datetime.datetime(settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NYSKIP"], 1, 1) - datetime.timedelta(days=1)
		for row in f:
			rowdata = row.split()
			tnr = int(rowdata[0])
			year = int(rowdata[1])
			if datatype == 'daily':
				dt = datetime.datetime(year,1,1) + datetime.timedelta(days= tnr-1)
			elif datatype == 'monthly':	
				dt = datetime.datetime(year,tnr,15)
			
			if (startdate == None or dt>=startdate) and (enddate == None or dt<=enddate):
				rchdata.addRowDict(Date=dt)
				rowdata =[common.strtofloatdef(s) for s in rowdata]
					
					
				rdata = {}	
				for j in range(len(substance_pars)):
					if substance_pars[j][1] != None:
						columnname = substance_pars[j][0]
						col = rchdata.getCol(columnname)
						if col == None:
	#						print "ADD col:",columnname
							rchdata.addColumn(datatype=float, name=columnname)
						rdata[columnname] = substance_pars[j][1](rowdata)
		
				rchdata.replaceRowDict(rchdata.rowCount() - 1, rdata) ## here we assume that output.rch has predefined order
		f.close()
	else:
		print("WARNING: file ", filename, " does not exist!")		
	return rchdata	
	

def prepare_pointsource_averages(project, watershednamelist = [], txtFileName = "", featureClass = "", callbacks = {}, startdate = None, enddate = None):
	"""
	prepares per catchment average pointsource loads
	project:catchments.TProject object
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
	txtFileName - name of output text file
	featureClass - name of output feature class 
	"""
	substances = list(zip(*callbacks)[0])
	if txtFileName != "":
		print("Preparing pointsource average loads in:" + txtFileName)
		ftxt = open(txtFileName,"w")
		header = ["CATCHMENTID"] + substances
		ftxt.write("\t".join(header)+"\n")	;
	if featureClass != "":
		print("Preparing pointsource average loads in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		gdbtools.AddField(featureClass, "CATCHMENTID", "LONG")
		for subst in substances:
			gdbtools.AddField(featureClass, subst, "DOUBLE")
		arcpy.DeleteRows_management(featureClass)	
		rows = arcpy.InsertCursor(featureClass)
		
	psloads = {}	
	for wID, wshed in project.watersheds.items():
		average_WB = {}
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			print("===============================================================")
			print("					 WATERSHED:", wshed.ProjectName())
			print("===============================================================")
			for cment in wshed.catchments:
				average_WB[cment.id] = {}
				for subst in substances:
					average_WB[cment.id][subst] = 0.0
				
			fig_entries = calibration.read_fig(settings.setupsDir + wshed.ProjectName() + "/"
										+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/"+"fig.fig")
			for fe in fig_entries:
				if fe.code == 7: ## recmon
					subbasinnr = int(fe.filename.replace("p.dat",""))
					cment = wshed.getSubbasin(subbasinnr)
					psser = read_pointsourcefile(settings.setupsDir + wshed.ProjectName() + "/"
										+ settings.defaultResSubDir+"/"+settings.defaultCaseSubDir + "/" + fe.filename, 
						 substance_pars = callbacks, startdate = startdate, enddate = enddate, 
						 datatype = 'monthly')
					for subst in substances:
						col = psser.getCol(subst)
						average_WB[cment.id][subst] = numpy.average([f for f in col.Data if f != None])
		
		psloads.update(average_WB)				
		if txtFileName != "":
			for cid in sorted(average_WB):
				lineitems = [str(cid)] + [str(average_WB[cid][subst]) for subst in substances]
				ftxt.write("\t".join(lineitems)+"\n")	;
		if featureClass != "":
			for cid in sorted(average_WB):
				v = dict([("HRUID",cid)] + [(subst,average_WB[cid][subst]) for subst in substances])
				row = rows.newRow()
				for fname, fvalue in v.items():
					try:
						row.setValue(fname, fvalue)
					except:
						pass	
				rows.insertRow(row)
	
	if txtFileName != "":
		ftxt.close()	
	if featureClass != "":
		del rows	
	return psloads	
