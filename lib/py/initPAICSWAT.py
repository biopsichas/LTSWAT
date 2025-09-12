# -*- coding: utf-8 -*-
"""
Created on Thu Mar 20 11:20:11 2014
Prepare PAICSWAT related files from Tproject
@author: Juris
"""
import os, shutil
import settings
from settings import TCatchmentType_table
import sqliteSetup
import config
#import catchments
import configparser
import calibration
import geopandas as gpd
import PG_helper
nodeFile="nodes.shp"
riverFile="upes.shp"
riverFileFields={
"riverIDField":("Catch","LONG"),
"riverFlowFromField":("Cach_F","LONG"),
"riverFlowToField":("Cach_T","LONG"),
"riverNodeFromField":("Node_F","LONG"),
"riverNodeToField":("Node_T","LONG")}
basinFile="basin.shp"
basinFileFields={
"SubbasinField":("Subbasin","TEXT"),
"SetupNameField":("Setup_name","TEXT"),
"gridCodeField":("GRIDCODE","LONG"),
"catchmentIDField":("cach_id","LONG"),
"catchmentFlowToField":("cachto","LONG"),
"catchmentAreakm2Field":("area","DOUBLE")}
transboundaryFile="transboundary.shp"
transboundaryFileFields={
"SubbasinField":("Subbasin","TEXT"),
"SetupNameField":("Setup_name","TEXT"),
"gridCodeField":("GRIDCODE","LONG"),
"transboundaryAddAreafield":("ADD_AREA","DOUBLE")}
basinsconnectionsFile="basins_connections.txt"
paicswatininame="paicswat.ini"
filecio_name = 'file_paicswat.cio'


class PAICSWAThelper:
	def __init__(self, aproject): ## aproject is of type catchments.TProject
		self.project = aproject 
		self.cp = configparser.ConfigParser() ## object to hold ini file data
		self.FillIniDefaults()
	def FillIniDefaults(self):
## GLobals section		
		if not self.cp.has_section("Globals"):
			self.cp.add_section("Globals")
		self.cp.set("Globals","BasePeriod","")  ## base period of simulation
		self.cp.set("Globals","CalibPeriod","")  ## calibration period of simulation
		self.cp.set("Globals","ValidPeriod","")  ## validation period of simulation
		self.cp.set("Globals","basedir",settings.setupsDir)  ## validation period of simulation
		self.cp.set("Globals","filecio",filecio_name)  ## file.cio override for PAICSWAT to be able to read converted SWAT+ outputs
		#self.cp.set("Globals","SWATExe", config.SWAT_EXE)  ## SWAT executable
		if not self.cp.has_section("Maps"):
			self.cp.add_section("Maps")
		if not self.cp.has_section("Observations"):
			self.cp.add_section("Observations")

	def PrepareShapes(self, directory, overwriteData = False): ## prepares node,catchment,line shapes for PAICSWAT
		outletOffset=1000000
## node shape file
		if overwriteData or not os.path.exists(directory+nodeFile):
			gdf = PG_helper.readSqlAsTable(f'select * from {PG_helper.getTableNameFromTuple(settings.RiverNodeFile)}',geomColumn='shape')
			gdf.to_file(directory+nodeFile)
		self.cp.set("Maps","NodesSHPFile",directory+nodeFile)
		self.cp.set("Maps","NodeIDField",settings.WatershedDefinitionVars["FIELDNAME_NODEID"])
## river shape file
		self.cp.set("Maps","RiversSHPFile",directory+riverFile)
		for k,f in riverFileFields.items():		
			self.cp.set("Maps",k,f[0])
		if overwriteData or not os.path.exists(directory+riverFile):
			rows=[]
			for cment in self.project.catchments.values():
				if cment.segment is not None and cment.catchment_type in [TCatchmentType_table.hasChannelOnly, TCatchmentType_table.hasChannelAndReservoir]:
					row={}
					print("Transfer segment to PAICSWAT", cment.id)
					row['shape']=cment.GetSegmentShape()
					row[riverFileFields["riverNodeFromField"][0]]=cment.segment.nodeFrom.id
					row[riverFileFields["riverNodeToField"][0]]=cment.segment.nodeTo.id
					row[riverFileFields["riverIDField"][0]]= cment.id
					if cment.segment.segmentTo:
						row[riverFileFields["riverFlowToField"][0]]= cment.segment.segmentTo.catchment.id
					elif cment.segment.outletTo:
						row[riverFileFields["riverFlowToField"][0]]=cment.segment.outletTo.id+outletOffset
					else:
						row[riverFileFields["riverFlowToField"][0]]= 0
					row[riverFileFields["riverFlowFromField"][0]]= 0  ## dummy
					rows.append(row)
			gdf=gpd.GeoDataFrame(rows, geometry='shape', crs=f"EPSG:{settings.CoordSyst.DefaultProj}")
			gdf.to_file(directory+riverFile)
## basin shape file
		self.cp.set("Maps","BasinsSHPFile",directory+basinFile)
		for k,f in basinFileFields.items():		
			self.cp.set("Maps",k,f[0])
		if overwriteData or not os.path.exists(directory+basinFile):
			rows=[]
			for cment in self.project.catchments.values():
				row = {}
				print("Transfer catchment to PAICSWAT",cment.id)
				row['shape']=cment.GetCatchmentShape()
				row[basinFileFields["SubbasinField"][0]]=cment.watershed.basinName
				row[basinFileFields["SetupNameField"][0]]=cment.watershed.watershedName
				row[basinFileFields["catchmentIDField"][0]]=cment.id
				if cment.segment.segmentTo:
					row[basinFileFields["catchmentFlowToField"][0]]=cment.segment.segmentTo.catchment.id
				elif cment.segment.outletTo:
					row[basinFileFields["catchmentFlowToField"][0]]=cment.segment.outletTo.id
				else:
					row[basinFileFields["catchmentFlowToField"][0]]=0
				row[basinFileFields["gridCodeField"][0]]=cment.localsubbasinnr
				row[basinFileFields["catchmentAreakm2Field"][0]]=cment.area / 1e6 ## catchment area in km^2
				rows.append(row)
			gdf=gpd.GeoDataFrame(rows, geometry='shape', crs=f"EPSG:{settings.CoordSyst.DefaultProj}")
			gdf.to_file(directory+basinFile)
## transboundary added area file
		self.cp.set("Maps","transboundaryBasinFile",directory+transboundaryFile)
		for k,f in transboundaryFileFields.items():		
			self.cp.set("Maps",k,f[0])
		if overwriteData or not os.path.exists(directory+transboundaryFile):
			rows=[]
			for extinl in self.project.externalcatchments.values():
				row = {}
				row['shape']=extinl.catchment.GetCatchmentShape()
				row[transboundaryFileFields["SubbasinField"][0]]=extinl.catchment.watershed.basinName
				row[transboundaryFileFields["SetupNameField"][0]]=extinl.catchment.watershed.watershedName
				row[transboundaryFileFields["gridCodeField"][0]]=extinl.catchment.localsubbasinnr
				row[transboundaryFileFields["transboundaryAddAreafield"][0]]=extinl.addedarea/1e6
				rows.append(row)
			for extinl in self.project.externalinlets.values():
				row = {}
				row['shape']=extinl.segmentTo.catchment.GetCatchmentShape()
				row[transboundaryFileFields["SubbasinField"][0]]=extinl.segmentTo.catchment.watershed.basinName
				row[transboundaryFileFields["SetupNameField"][0]]=extinl.segmentTo.catchment.watershed.watershedName
				row[transboundaryFileFields["gridCodeField"][0]]=extinl.segmentTo.catchment.localsubbasinnr
				row[transboundaryFileFields["transboundaryAddAreafield"][0]]=-extinl.segmentTo.catchment.area/1e6
				rows.append(row)
				
			if len(rows)>0:
				gdf=gpd.GeoDataFrame(rows, geometry='shape', crs=f"EPSG:{settings.CoordSyst.DefaultProj}")
				gdf.to_file(directory+transboundaryFile)

## basins_connections.txt file
		self.cp.set("Maps","ConnectionFile",directory+basinsconnectionsFile)
		cfile=open(directory+basinsconnectionsFile,'w',encoding="utf-8")
		cfile.write("Subbasin\tSetup_Name\tOutlet_GRIDCODE\tSetupID\tOutletID\tTo_Basin_Subbasin\tTo_Basin\tTo_Basin_GRIDCODE\tInletID\tMultiplier\n")
## add connections			
		for cment in self.project.catchments.values():
#			print "Test ",cment.id
			ot=cment.outletType()
			if ot in [1,2]:
				conn=[]
				conn.append(cment.watershed.basinName)
				conn.append(cment.watershed.watershedName)
				conn.append(str(cment.localsubbasinnr))
				conn.append(cment.watershed.basinName+"_"+cment.watershed.watershedName)
				conn.append(cment.watershed.basinName+"_"+cment.watershed.watershedName+"_"+str(cment.localsubbasinnr))
				if ot == 1:
					cto=cment.catchmentTo()
					conn.append(cto.watershed.basinName)
					conn.append(cto.watershed.watershedName)
					conn.append(str(cto.localsubbasinnr))
					conn.append(cto.watershed.basinName+"_"+cto.watershed.watershedName+"_"+str(cto.localsubbasinnr))
				else:
					conn.append("")
					if cment.segment.outletTo:
						conn.append(cment.segment.outletTo.name)
					else:
						conn.append("")
					conn.append("0")
					conn.append("OUT")
				conn.append("1.0")
				cfile.write("\t".join(conn)+'\n')
			if ot == 3: ## water transfers
				for wt in cment.segment.outletTo.transfersto:
					conn=[]
					conn.append(cment.watershed.basinName)
					conn.append(cment.watershed.watershedName)
					conn.append(str(cment.localsubbasinnr))
					conn.append(cment.watershed.basinName+"_"+cment.watershed.watershedName)
					conn.append(cment.watershed.basinName+"_"+cment.watershed.watershedName+"_"+str(cment.localsubbasinnr))
					cto = wt.segmentTo.catchment
					conn.append(cto.watershed.basinName)
					conn.append(cto.watershed.watershedName)
					conn.append(str(cto.localsubbasinnr))
					conn.append(cto.watershed.basinName+"_"+cto.watershed.watershedName+"_"+str(cto.localsubbasinnr))
					conn.append(str(wt.multiplier))
					cfile.write("\t".join(conn)+'\n')					
		cfile.close()				
	def PrepareObs(self):
		self.cp.set("Observations","Qobs",settings.Q_DATA)    ## Q measurement data
		self.cp.set("Observations","WQobs",settings.WQ_DATA)  ## WQ measurement data
	def SetupPath(self, watershed):
		return settings.setupsDir+watershed.ProjectName()+"/"

	def PrepareProjects(self, watershednamelist = []):
		i = 1
		castalist_q = calibration.read_catchment_station_featureclass(settings.Q_STATIONS_CATCHMENTS)
		castalist_wq = calibration.read_catchment_station_featureclass(settings.WQ_STATIONS_CATCHMENTS)
		for wshed in self.project.watersheds.values():
			if watershednamelist == [] or  wshed.ProjectName() in watershednamelist:

				psec = "Project."+str(i)
				if not self.cp.has_section(psec):
					self.cp.add_section(psec)
				self.cp.set(psec,"Name",wshed.ProjectName(delimiter="_"))
				self.cp.set(psec,"Directory",self.SetupPath(wshed))
				self.cp.set(psec,"DefaultCase",settings.defaultCaseSubDir)		
	
				stlist = calibration.watershed_station_list(wshed, castalist_q)
				self.cp.set(psec,"QStationID",",".join([str(sta[0]) for sta in stlist]))
				self.cp.set(psec,"QReachNr",",".join(["R"+str(sta[1]) if wshed.catchments[sta[1]-1].hasReservoir() and sta[3] != 0 else str(sta[1]) for sta in stlist]))
				self.cp.set(psec,"QStationMult",",".join([str(sta[2]) for sta in stlist]))
				self.cp.set(psec,"QCalib","")
				self.cp.set(psec,"QValid","")
	
				stlist = calibration.watershed_station_list(wshed, castalist_wq)
				self.cp.set(psec,"WQStationID",",".join([str(sta[0]) for sta in stlist]))
				self.cp.set(psec,"WQReachNr",",".join(["R"+str(sta[1]) if wshed.catchments[sta[1]-1].hasReservoir() and sta[3] != 0 else str(sta[1]) for sta in stlist]))
				self.cp.set(psec,"WQStationMult",",".join([str(sta[2]) for sta in stlist]))
				self.cp.set(psec,"WQCalib","")
				self.cp.set(psec,"WQValid","")
				i+=1
	def WritePAICSWATIni(self,filename):
		inifile = open(filename,'w')
		self.cp.write(inifile)
		inifile.close
		return None
	def PrepareAll(self, PAICSWATDataDir = settings.PAICSWAT_ROOT + "\\Data", PAICSWAT_INI = settings.PAICSWAT_INI, overwriteData = False, watershednamelist = []):
		print("Preparing PAICSWAT inputs")
		self.FillIniDefaults()
		if not os.path.exists(PAICSWATDataDir):
			os.makedirs(PAICSWATDataDir)
		if not os.path.exists(os.path.split(PAICSWAT_INI)[0]):
			os.makedirs(os.path.split(PAICSWAT_INI)[0])
		self.PrepareShapes(PAICSWATDataDir + "\\", overwriteData)
		self.PrepareObs()
		self.PrepareProjects()
		self.WritePAICSWATIni(PAICSWAT_INI)
	
def prepare_PAICSWAT(project, PAICSWATDataDir = settings.PAICSWAT_ROOT + "/Data", PAICSWAT_INI = settings.PAICSWAT_INI, overwriteData = False, watershednamelist = []):
	"""
	prepares PAICSWAT.INI file and geometry Data
	project: catchments.TProject object
	PAICSWATDataDir directory under which to place paicswat geometry and connections data file
	PAICSWAT_INI - location of PAICSWAT.INI file
	overwriteData - whether to overwrite shp file in datadir
	"""
	psw = PAICSWAThelper(project)
	psw.PrepareAll(PAICSWATDataDir, PAICSWAT_INI, overwriteData, watershednamelist)
	#del psw
	if os.path.exists(config.PAICSWAT_EXE):
		try:
			shutil.copyfile(config.PAICSWAT_EXE, os.path.split(PAICSWAT_INI)[0]+"\\"+os.path.split(config.PAICSWAT_EXE)[1])
		except:
			pass

FigNames={0:'finish', 1:'subbasin', 2:'route', 3:'routres', 4:'transfer', 5:'add', 6:'rechour',7:'recmon',
 8:'recyear', 9:'save', 10:'recday', 11:'reccnst', 12:'structur',  14:'saveconc',  16:'autocal'}


def createFigEntry(objtype, ghydstornum, objnum, filename=None, filename2=None, innum=None, innum2=None):
	fig = {}
	fig['figname'] = FigNames[objtype]
	fig['hydstornum'] = ghydstornum
	fig['objtype'] = objtype
	fig['objnum'] = objnum # == innum for add,
	fig['filename'] = filename
	fig['filename2'] = filename2
	fig['innum'] = innum
	fig['innum2'] = innum2
	fig['data']=0.0
	return fig


def PrepareFig(wshed):
	inflowlevel={}
	for cment in wshed.catchments:
		inflowlevel[cment.localsubbasinnr]=-1
	b = True
	while b:
		b = False;
		for cment in wshed.catchments:
			b1 =True
			maxlevel = -1
			for c in cment.segment.inlets:
				if c.catchment.watershed==wshed:
					b1 = b1 and (inflowlevel[c.catchment.localsubbasinnr] >= 0)
					maxlevel = max(maxlevel, inflowlevel[c.catchment.localsubbasinnr]);
			if b1:
				inflowlevel[cment.localsubbasinnr] = maxlevel + 1
			else:
				b = True
	maxlevel = 0
	for cment in wshed.catchments:
		maxlevel = max(maxlevel, inflowlevel[cment.localsubbasinnr])

	figentries = []
	basinhydstor={}
	ghydstornum=1

	resid=1
	# reservoir local numbers
	resnums={}
	for cment in wshed.catchments:
		# if cment.catchment_type is TCatchmentType_table.hasNoChannelAndReservoir: continue
		# if not cment.hasReservoir(): continue
		if not sqliteSetup.CatchmentSetup.hasSWATReserv(cment): continue
		resnums[cment.localsubbasinnr]=resid
		resid=resid+1


	# routing units === catchments
	# TODO + pointsources and inlets
	for cment in wshed.catchments:
		fig=createFigEntry(1, ghydstornum, cment.localsubbasinnr,
						   filename='{:05d}0000.sub'.format(cment.localsubbasinnr) )
		figentries.append(fig)
		basinhydstor[cment.localsubbasinnr] = ghydstornum
		ghydstornum=ghydstornum+1

	reachhydstor={}
	objnum={5:1,3:1}
	for j in range(maxlevel+1):
		for cment in wshed.catchments:
			if inflowlevel[cment.localsubbasinnr]==j:
				hps = basinhydstor[cment.localsubbasinnr]
				# inflows
				for c in cment.segment.inlets:
					if c.catchment.watershed == wshed:
						objtyp=5
						fig = createFigEntry(objtyp, ghydstornum, objnum[objtyp],
											 innum = reachhydstor[c.catchment.localsubbasinnr],
											 innum2=hps)
						objnum[objtyp]=objnum[objtyp]+1
						figentries.append(fig)
						hps = ghydstornum
						ghydstornum=ghydstornum+1
				# reach
				objtyp = 2
				fig = createFigEntry(objtyp, ghydstornum, cment.localsubbasinnr,
								innum=hps,
								filename = '{:05d}0000.rte'.format(cment.localsubbasinnr),
								filename2='{:05d}0000.swq'.format(cment.localsubbasinnr))
				figentries.append(fig)
				hps = ghydstornum
				ghydstornum = ghydstornum + 1
				if cment.hasReservoir():
					objtyp = 3
					reservoirNr=resnums[cment.localsubbasinnr]
					resfile='{:05d}0000.res'.format(cment.localsubbasinnr)
					fig = createFigEntry(objtyp, ghydstornum,
										 reservoirNr,
										 innum = hps,
										 innum2 = cment.localsubbasinnr, # innum2==subbasin nr for reservoir (?)
										 filename=resfile,
										 filename2='{:05d}0000.lwq'.format(cment.localsubbasinnr))
					fig['localsubbasinnr']=cment.localsubbasinnr
					objnum[objtyp] = objnum[objtyp] + 1
					figentries.append(fig)
					hps = ghydstornum
					ghydstornum = ghydstornum + 1
				reachhydstor[cment.localsubbasinnr]=hps
	objtyp = 0
	fig = createFigEntry(objtyp,0,0)
	figentries.append(fig)
	return figentries
def saveFig(figentries, filename):
	with open(filename, 'w') as f:
		for fig in figentries:
			# first line
			s=f"{fig['figname']:10}{fig['objtype']:6}"
			if fig['objtype']!=0:
				s=s+f"{fig['hydstornum']:6}"
			if fig['objtype'] in [1,2,3,4,6,7,8,9,10,11,14,16]:
				s = s + f"{fig['objnum']:6}"
			elif fig['objtype'] in [5,12]:
				s = s + f"{fig['innum']:6}"
			if fig['objtype'] in [2, 3, 4, 9, 14, 16]:
				s = s + f"{fig['innum']:6}"
			elif fig['objtype'] in [5]:
				s = s + f"{fig['innum2']:6}"
			else:
				s=s+"      "
			s = s + "      "
			if fig['objtype'] in [2, 4, 7, 8, 10, 11, 12]:
				s = s + f"{fig['data']:6.3f}"
			else:
				s = s + "      "
			s = s + "      "
			s=s+'\n'
			f.write(s)
			# second line
			if fig['objtype'] in [1,2,3,6,7,8,9,10,11,14,16]:
				s=f"          {fig['filename']:13}"
				if fig['objtype'] in [2,3]:
					s = s + f"{fig['filename2']:13}"
				s=s+'\n'
				f.write(s)






def FillPaicSwat(wshed):
	from PAICSWAT_defs import filecio_template

	casedir = settings.setupsDir + wshed.ProjectName() + "/" + f"{settings.defaultCaseSubDir}\\"
	if os.path.isdir(casedir):
		print('Prepare PAICSWAT for:', wshed.ProjectName())
		filecio_str = filecio_template.format(
			NBYR=settings.SimulationPeriod["NBYR"],
			IYR=settings.SimulationPeriod["IYR"],
			IDAF=settings.SimulationPeriod["IDAF"],
			IDAL=settings.SimulationPeriod["IDAL"],
			NYSKIP=settings.SimulationPeriod["NYSKIP"]
		)
		filecio = casedir+f"{filecio_name}"
		with open(filecio ,"w") as f:
			f.write(filecio_str)

		figentries=PrepareFig(wshed)
		filefigfig = casedir+"fig.fig"
		saveFig(figentries, filefigfig)
		for fe in figentries:
			if fe['objtype']==3: # reservoir files
				with open(casedir+fe['filename'], 'w') as f:
					f.write(f"{fe['filename']}\n{fe['localsubbasinnr']}")
	else:
		print(f'InitPAICSWAT: Warning case directory {wshed.ProjectName()}/{settings.defaultCaseSubDir} does not exist!')


def FillPaicSWAT_forsetups(project, watershednamelist=[]):
		print("Root directory of watersheds:" + settings.setupsDir)
		for wID, wshed in project.watersheds.items():
			## Here by selective if statements one can manually control which setups to regenerate
			if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
				FillPaicSwat(wshed)
