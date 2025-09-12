#import arcpy
#import gdbtools
from typing import Set, Any, List, Dict, Iterable, Optional, Tuple
from enum import Enum, unique
import pandas as pnd
import datetime
import config
import settings
from settings import TCatchmentType_table
import os,sys,datetime,csv
import observations
import drainage,atmosphericdeposition,bufferstrips,management,lakesReservoirs,precipCorrection,riverdata,regionalization,pointsources,lup
import PG_helper
import numpy as np
import wgndata
import convertOutputToPAICSWAT
## classes for storing initial catchments, river segments, nodes, watersheds, rivers, outlets
#defcoordSyst=arcpy.SpatialReference()
#defcoordSyst.loadFromString(settings.defcoordSystTxt)

class WatershedSWATSetup:
	SetupDIR=None
	CaseDIR=None

## class for storing watershed (corresponding to one SWAT setup)
class TWatershed:
	def __init__(self, aid, abasinName, awatershedName): ## constructor
		self.id = aid
		self.basinName = abasinName
		self.watershedName = awatershedName
		self.catchments:List[TCatchment] = []  ## list initialized in constructor
		self.mdbSetup = None  ## object of class TmdbSetup
		self.weatherstations = {} ## list of weather stations in watershed by observation type		
		self.project = None ## object of type TProject == parent
		###################################################
		self.Successors=list() #downstream watersheds
		self.Predecessors=list() #upstream watersheds
		#self.Skip=False	#skip watershed from calculation/optimization
		#self.CalcUUID=None	# calculation universally unique identifier
		# basin level coefficients
		self.coefficients = None
		self.swat = WatershedSWATSetup()
		self.swat.SetupDIR = settings.SETUPDIRNAME
		self.swat.CaseDIR = settings.defaultCaseSubDir
		
	def ProjectName(self,delimiter="/"): ## returns name of watershed consisting of basinname and watershed name
		return self.basinName+delimiter+self.watershedName
	def getSubbasin(self,subbasinnr): ## returns object of type TCatchment or None by subbasinnr
		result = None
		if ((subbasinnr>0) and (subbasinnr<=len(self.catchments))):
			result = self.catchments[subbasinnr-1]
		return result
	def getHRU(self,subbasinnr,hrunr): ## returns object of type THRU or None by subbasinnr and hurnr
		subbasin = self.getSubbasin(subbasinnr)
		if (subbasin):
			result = subbasin.getHRU(hrunr)
		return result

	@property
	def HRUcount(self):
		result = 0
		for c in self.catchments:
			result+=len(c.HRUs)
		return result

	@property
	def catchments_with_reservoir(self):
		return [c for c in self.catchments if c.hasReservoir()]

	@property
	def catchments_with_lakes(self):
		return [c for c in self.catchments if c.hasLakes()]

	def GetWeatherStationLocalNr(self,wid,catchmentNr): ## wid - type as defined in observations.weatherdatatypes
		result=-1
		if (catchmentNr>=0) and (catchmentNr<len(self.catchments)):
			if (wid in self.catchments[catchmentNr].weatherstations) and (wid in self.weatherstations):
				result=self.weatherstations[wid].index(self.catchments[catchmentNr].weatherstations[wid].id)
		return result
	def getDependencies(self): ## returns on which watersheds the watershed is dependent directly!
		result=set()
		for cment in self.catchments:
			for inl in cment.segment.inlets:
				if inl.catchment.watershed!=self:
					result.add(inl.catchment.watershed)
			for wt in cment.segment.transfersfrom:
				for rs in wt.outletFrom.segments:
					if rs.catchment.watershed!=self:
						result.add(rs.catchment.watershed)
		return result
	def getHierarchyLevel(self, wlist=[]):  ## returns hierarchical level of the watershed
		result = 0
		if False:# or self in wlist:  ## this debug code is for testing of recursions
			print("Recursive:",[w.id for w in wlist], " @ ", self.id)
		else:	
			wlist.append(self)		
			for dep in self.getDependencies():
				result=max(result,dep.getHierarchyLevel(wlist)+1);
		return result
	def numberOfHRUs(self):  ## return number of HRUs in waterhed
		result=0
		for cment in self.catchments:
			result+=len(cment.HRUs)
		return result

	def PrepareInlets(self):
		"""
		!!!! CALL project.SetWatershedsDependencies() before PrepareInlets() 
		"""
		#import re,shutil, decimal
		#import io
		def ouputFile2Recall(sourceFile,destFile):
			# renamedict = dict(zip(
			# 	['yr', 'jday', 'flo', 'sed', 'orgn', 'sedp', 'no3', 'solp', 'chla',
			# 	'nh3', 'no2', 'cbod', 'dox', 'san', 'sil', 'cla', 'sag', 'lag', 'grv', 'null'],
			# 	['yr', 't_step', 'flo', 'sed', 'ptl_n', 'ptl_p', 'no3_n', 'sol_p','chla', 
			# 	'nh3_n', 'no2_n', 'cbn_bod', 'oxy', 'sand', 'silt', 'clay','sm_agg', 'lg_agg', 'gravel', 'tmp']))
			#['jday', 'mon', 'day', 'yr','name', 'type', 'flo', 'sed', 'orgn', 'sedp', 'no3', 'solp', 'chla', 'nh3', 'no2', 'cbod', 'dox', 'san', 'sil', 'cla', 'sag', 'lag', 'grv', 'null']
			renamedict = dict(zip(['null'],['tmp']))
			d=pnd.read_csv(sourceFile,sep='\s+',header=0)#,skiprows=[0,2]
			#d.drop(["mon","day","name","type"],axis=1,inplace=True)
			d.rename(columns=renamedict,inplace=True)
			#col_order = [d.columns[1],d.columns[0]]+ list(d.columns[2:])
			#d =d[col_order]
			d['name'] = d['name'].apply(lambda s: '{0:_<7}'.format(s))
			d['type'] = d['type'].apply(lambda s: '{0:_<15}'.format(s))
			y = np.array(d['yr'])
			year_count = np.max(y)-np.min(y) +1
			with open(destFile,"w",newline="") as f:
				f.write(f"recall.rec: written by script on {datetime.datetime.now()}\n")
				f.write(f"{year_count}\n")
				import csv
				d.to_csv(f, sep=" ", index=False, header=True,float_format='%.7g')
		
		#destFiles = []
		errorStr = None
		# inlets from other watersheds
		for cment in self.catchments:
			inlets=set([inl.catchment for inl in cment.segment.inlets if inl.catchment.watershed!=cment.watershed])
			for tr in cment.segment.transfersfrom:
				for outls in tr.outletFrom.segments:
					ocment = outls.catchment
					if ocment.watershed!=cment.watershed:
						inlets.add(ocment)
			if len(inlets)>0: 
				for inl in inlets:
					sourceFile=f"{settings.MAINPATH_SETTINGS}Projects/{inl.watershed.swat.SetupDIR}/Watersheds/{inl.watershed.ProjectName()}/{inl.watershed.swat.CaseDIR}/{inl.id}.out"
					if not os.path.exists(sourceFile):
						errorStr = f"Error in {self.watershedName} \nInlet file not exists {sourceFile}\n"
						return errorStr
					destFile=f"{settings.MAINPATH_SETTINGS}Projects/{self.swat.SetupDIR}/Watersheds/{self.ProjectName()}/{self.swat.CaseDIR}/extinl{inl.id}.rec"
					try:
						ouputFile2Recall(sourceFile,destFile)
					except Exception as e:
						errorStr = f"Error in inlets {self.watershedName} \nException {e}\n"
						return errorStr

			for inl in cment.segment.externalinlets:
				if inl.id not in settings.transBoundaryInlets:
					continue
				sourceFile=self.getTransboundaryInletsFileName(inl)
				if not os.path.exists(sourceFile):
					errorStr = f"Error in {self.watershedName} \nTransboundary inlet file not exists {sourceFile}\n"
					return errorStr
				destFile=f"{settings.MAINPATH_SETTINGS}Projects/{self.swat.SetupDIR}/Watersheds/{self.ProjectName()}/{self.swat.CaseDIR}/transbinl{cment.id}.rec"
				try:
					ouputFile2Recall(sourceFile,destFile)
				except Exception as e:
					errorStr = f"Error in transboundary inlet {self.watershedName} \nException {e}\n"
					return errorStr
		return errorStr
		# inlets from external watersheds (by)
	def getTransboundaryInletsFileName(self,inlet):
		extSourcesFile = settings.transBoundaryInlets[inlet.id]['External_WATOUT']
		sourceFile=f"{settings.MAINPATH_SETTINGS}Projects/{self.swat.SetupDIR}/Watersheds/{self.ProjectName()}/{self.swat.CaseDIR}/{extSourcesFile}"
		return sourceFile

	def CalculateBySWATPlus(self, PrepareInlets=True,stdout=sys.stdout, stderr=sys.stderr,MaxExeTime=3600,
							exportToPAICSWAT=True):
		""" Calculate watershed
		    1. Update inlets
		    2. Run SWAT
		"""
		ErrStr = None
		if PrepareInlets:
			ErrStr = self.PrepareInlets()
		if ErrStr is None:
			#projDir=self.ProjectName()+"/"
			#subdir=settings.defaultResSubDir+"/"+settings.defaultCaseSubDir
			#fineetupsDir = projectDir+"Watersheds"+"\\"
			#projPath="{setupsDir}{projDir}{subdir}".format(setupsDir=settings.setupsDir, projDir=projDir, subdir=subdir)
			projPath = f"{settings.MAINPATH_SETTINGS}Projects/{self.swat.SetupDIR}/Watersheds/{self.ProjectName()}/{self.swat.CaseDIR}/"
			import RunExe
			#commandLine='"{inletsExe}" "{paicswatini}" -1 "{watershedID}"'.format(inletsExe=config.UPDATEINLETS_EXE, paicswatini=settings.PAICSWAT_INI, watershedID=watershed.ProjectName(delimiter="\\"))
			#print(commandLine)
			#RunExe.RunExecutable(comandLine=commandLine)
			
			ErrStr = RunExe.RunExecutable(comandLine=config.SWAT_EXE,
								MaxExeTime=MaxExeTime, cwd=projPath, stdout=stdout, stderr=stderr)
			if ErrStr is None:
				try:
					convertOutputToPAICSWAT.convertAll(projPath, startdate=datetime.datetime(
														settings.SimulationPeriod["IYR"] + settings.SimulationPeriod["NYSKIP"], 1, 1)
													)
				except Exception as e:
					print("Convert to PAICSWAT error!")
					import traceback
					traceback.print_exc()

			return ErrStr
		else:
			return ErrStr
	## class for storing outlet
	def renumberHRUs(self):
		""" 
		function assigns watershed hru numbers
		"""
		n = 1
		for cment in self.catchments:
			for hru in cment.HRUs:
				hru.HRUnumWatershed = n
				n+=1

class TOutlet:
	id = -1
	name = ""
	def __init__(self, aid, aname):
		self.id = aid 
		self.name = aname
		self.transfersto:List[TRiverSegment] = [] ## list of river segments to which water from this outlet is transferred
		self.segments:List[TRiverSegment] = [] ## segments from which outflow is generated


## class for storing catchment data
class TCatchment:
	def __init__(self):  ## concstructor of TCatchment class
		self.id = -1
		self.shape = None  ## polygon shape of catchment
		self.watershed = None ## watershed to which catchment belongs
		self.segment:TRiverSegment = None ## main river segment (object of type TRiver segment) of catchment
		self.localsubbasinnr = 0  ## local numbering (starting from 1!!!!) of subbasin in watershed, 
		self.HRUs:List[THRU] = [] ## list of HRUs in catchment
		self.elevation = 0 ## in m, average terrain elevation in subbasin
		self.totHRUArea = 0 ## in m^2 sum of HRU areas
		self.weatherstations={} ## list of weather stations by parameter (T,Prec,W10,RHUM,Solar)
		self.centroidXY=(0,0) ## centroid of catchment in projected coordinates
		self.centroidLonLat=(0,0) ## centroid of catchment in Lat/Lon coordinates
		self.area = 0  ## area of catchment in m^2
		self.externalarea = 0 ## area of catchment in m^2 outside modelling domain
		self.totalarea=0 ## area of catchment with all watershed in m^2
## SWAT related variables		
		self.atmosphericdeposition=[] ## list containing atmospheric deposition [concNH4 (mgN/l),concNO3 (mgN/l),drydepNH4 (kgN/ha/year),drydepNO3 (kgN/ha/year)]
		self.bufferstripwidth = 0.0 ## buffer strip width for a catchment
		self.filter_ratio = None ## ratio of field area to tlter strip area
		self.lakes = lakesReservoirs.TlakeInfo()
		self.reservoirs = lakesReservoirs.TlakeInfo()
		self.annualprecipitation=0.0 ## annual average precipitation amount mm/year, if 0.0, then is not used
		self.regionalCode="" ## hydrological region code of catchment
		self.regionalWatershedCode="" ## hydrological region code of catchment watershed
		self.pointSources:List[int]=[] ## list of pointsource IDs for a catchment
		self.lupupdate={} ## list of landuse update fractional coefficients for a catchment per landuse group
		self.additional_wetland_area = 0.0 ## additional area in m^2 of wetlands in catchment
		self.catchment_type:TCatchmentType_table=TCatchmentType_table.undef
		self.swat = None
		self.coefficients = None
	def slope(self):
		area = 0
		slope= 0
		for hru in self.HRUs:
			area+=hru.area
			slope+=hru.slope*hru.area
		return 0 if area<1 else slope/area
	def GetSegmentShape(self):
		fn_segmentid = settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"]
		sql = f'''select {fn_segmentid},shape from {PG_helper.getCompleteTableName(settings.RiverSegmentFile)} 
				where {fn_segmentid} = {self.segment.id}'''
		gdf = PG_helper.readSqlAsTable(sql, geomColumn='shape')
		if len(gdf)==1:
			return gdf.iloc[0]['shape']
		else:
			return None
	def GetCatchmentShape(self):
		fn_catchmentid = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
		sql = f'''select {fn_catchmentid},shape from {PG_helper.getCompleteTableName(settings.CatchmentFile)} 
				where {fn_catchmentid} = {self.id}'''
		gdf = PG_helper.readSqlAsTable(sql, geomColumn='shape')
		if len(gdf)==1:
			return gdf.iloc[0]['shape']
		else:
			return None

###################################
	def hasReservoir(self):
		return self.reservoirs.psa>0.0

	def hasLakes(self):
		return self.lakes.psa>0.0

	#def hasSegment(self):
	#	return self.segment.nodeFrom is not None and self.segment.nodeTo is not None:

	def hasHRUs(self):
		return len(self.HRUs)>0

	def catchmentTo(self):  ## function returns catchment to which outflow from current catchment is directed (or None if flow is to the outlet)
		r = None
		if self.segment!=None:
			if self.segment.segmentTo!=None:
				r = self.segment.segmentTo.catchment
		return r

	def outletType(self):  ## function returns outlet type of the catchment 0 - outlet to same watershed, 1 - internal outlet, 2- external outlet, 3 - outlet with water transfer
		if self.segment==None:
			return -1
		cto = self.catchmentTo()
		if cto == None:
			if self.segment.outletTo != None:
				if len(self.segment.outletTo.transfersto)>0:
					return  3
				else:	
					return 2
			else:
				return 2
		elif cto.watershed == self.watershed:
			return 0
		else:
			return 1
	def totalHRUArea(self):  ## function sums total area of all HRUs in the catchment
		result = 0
		for hru in self.HRUs:
			result +=hru.area
		return result

	def minimal_outlow(self,minimal_outlow_modulus):
		if minimal_outlow_modulus != None and minimal_outlow_modulus>0.0:
			oflow = minimal_outlow_modulus*self.totalarea/1000/86400.0
		else:
			oflow = 0.0
		return oflow

	def get_coefficient(self, table, coef_name, default_value):
		value = default_value
		dfc = self.coefficients
		if dfc is not None:
			dfc = dfc[dfc['table'] == table]
			for r in dfc.itertuples(index=False):
				if r.coefficient == coef_name:
					value = r.value
		return value


	def calc_volmult(self,active_depth,dry_fraction, minimal_outlow, drying_days):
		volmult = 1
		if self.reservoirs.psa>0.0 and active_depth != None:
			depth = self.reservoirs.pvol / self.reservoirs.psa
			if depth>active_depth:
				volmult =active_depth/depth
				vnew = self.reservoirs.tot_volume*volmult
				vmin = drying_days / (1-dry_fraction+0.00001) * minimal_outlow /1e4 * 86400.0
				if vnew < vmin and self.reservoirs.pvol>0.0:
					volmult = min(1.0, vmin/self.reservoirs.tot_volume)
		return volmult

	def getHRU(self,hrunr): ## function returns HRU by local number
		result = None
		if ((hrunr>0) and (hrunr<=len(self.HRUs))):
			result = self.HRUs[hrunr-1]
		return result
	def appendHRU(self, hru):
		""" 
		appends on hru to list of catchment HRUs
		"""		
		self.HRUs.append(hru) ## add HRU to HRU list of catchment
		hru.HRUnumSubbasin = len(self.HRUs)			
		hru.catchment = self		
## class holding river nodes	
class TRiverNode:
	def __init__(self):
		self.shape = None ## point shape object of node
		self.id = -1
		self.elevation=0
## class holding river segments
class TRiverSegment:
	def __init__(self): ## constructor
		self.inlets = [] ## list of model inlets to the segment
		self.externalinlets = [] ## list of external inlets to the segment
		self.transfersfrom:List(TTransfer) = [] ## list of water transfers from outlets
		self.shape = None ## polyline shape geometry of the segment
		self.catchment:TCatchment = None ## catchment (TCacthment object) to which segment is bound
		self.nodeFrom:TRiverNode = None  ## node (TRiverNode) object at the start of the segment
		self.nodeTo:TRiverNode = None ## node (TRiverNode) object at the end of the segment
		self.segmentTo:TRiverSegment = None ## segment to which current segment is flowing or None in case of outlet
		self.outletTo:TRiverSegment = None ## outlet to which current segment is flowing or None in case of internal connection
		self.id = -1  ## id of the segment
		self.length = 0 ## length of segment in m
		self.depth = 0.0 ## depth of segment
		self.width = 0.0 ## width of segment
		self.ManningCoef = 0.0 ## manning coefficient

	def getShape(self,segmentFC):
		#rows = arcpy.SearchCursor(segmentFC,"\"{0}\"={1}".format(settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],self.id))
		#row = next(rows)
		#return row.Shape
		#del rows
		return None

	def outletType(self):# 0 - outlet to same watershed, 1 - internal outlet, 2- external outlet
		return catchment.outletType()

	def isInletFromAnotherWatershed(self): ## function returns True if segment has inlets from segments from another watershed or water transfer from outlet
		if len(self.transfersfrom)>0:
			return True
		i=0
		while i<len(self.inlets):
			if self.inlets[i].catchment.watershed!=self.catchment.watershed:
				return True
			i+=1
		return False

	def getSegmentSlopeFromNodes(self,defaultSlope=0.0): ## calculates segment slope from endpoint elevations if they are given
		slope=defaultSlope
		if (self.nodeFrom!=None) and (self.nodeTo!=None):
			z1=self.nodeFrom.elevation
			z2=self.nodeTo.elevation
			if (z1!=None) and (z2!=None):
				slope=abs(z2-z1)/self.length
		return slope

## class holding external inlet		
class TExternalInlet:
	def __init__(self):
		self.id = -1 ## id of external inlet
		self.name = "" ## name of external inlet
		self.segmentTo = None ## segment (TRiverSegment) to which external inlet is directed
		self.externalarea = 0.0 ## area m^2 outside modelling domain for that inlet
## class holding external catchment areas
class TExternalCatchment:
	def __init__(self):
		self.id = -1 ## id
		self.catchment = None ## catchment (TCatchment object) to which additional area must be added
		self.addedarea = 0  ## additional area of catchment outside modelling domain in m^2
## class holding water transfer objects (outlet->another inlets)
class TTransfer:
	def __init__(self):
		self.id = -1 ## id
		self.outletFrom:TOutlet = None ## outlet from which water is taken
		self.segmentTo:TRiverSegment = None ## segment to which water is transfered
		self.multiplier = 1.0 ## multiplier for amount of water
## class for landuse class
class TLanduse:
	def __init__(self,aid,acode):
		self.id = aid
		self.code = acode
## class for soil class
class TSoil:
	def __init__(self,aid,acode):
		self.id = aid
		self.code = acode
## class storing data abount global HRUs
class THRU:
#class THRU(object):
#	__slots__=[]
	def __init__(self):
		self.id = -1
		self.catchment = None ## tcatchment object
		self.landuse:TLanduse = None  ## Tlanduse object
		self.soil:TSoil = None ## Tsoil object
		self.slopeclass = -1
		self.area = 0  ## in m^2
		self.slope = 0  ## in percent rise
		self.drainedfraction= 0.0 ## percent of drained area in HRU
		self.HRUnumSubbasin = 0 ## local numbering (starting from 1!!!!) of HRU in subbasin, 
		self.HRUnumWatershed = 0 ## local numbering (starting from 1!!!!) of HRU in watershed, 
		self.county_area_fractions = None ## dict object storing relative fractions of hru.area in each of the of the counties HRU belongs (key - countyid, value = fraction)
		self.largeFarmAreaFraction=0.0 ## fraction of area of "large farms" per HRU
		self.cropmanagement = None ## link to management.TcropManagement object
	def getcropmanagementProject(self):
		return self.cropmanagement if self.cropmanagement!=None else self.catchment.watershed.project.mgtproj
	def getcropmanagementEntry(self):
		mgtproj = self.getcropmanagementProject() 
		return mgtproj.data.get(self.landuse.code)
	def __copy__(self):
		copyhru = THRU()		
		copyhru.id = self.id
		copyhru.catchment = self.catchment
		copyhru.landuse = self.landuse
		copyhru.soil = self.soil
		copyhru.slopeclass = self.slopeclass
		copyhru.area = self.area
		copyhru.slope = self.slope
		copyhru.drainedfraction= self.drainedfraction
		copyhru.HRUnumSubbasin = self.HRUnumSubbasin
		copyhru.HRUnumWatershed = self.HRUnumWatershed
		copyhru.county_area_fractions = self.county_area_fractions
		copyhru.largeFarmAreaFraction = self.largeFarmAreaFraction
		copyhru.cropmanagement = self.cropmanagement
		return copyhru
# class storing catchments, river segments, nodes, watersheds, outlets, hrus
class TProject:
	readDrainage=drainage.readDrainage ## assign method for reading drainage
	readAtmosphericDeposition=atmosphericdeposition.readAtmosphericDeposition ## assign method for reading atmospheric deposition
	readBufferStrips=bufferstrips.readBufferStrips ## assign method for reading buffer strip width
	readLakeReservoirInfo=lakesReservoirs.readLakeReservoirInfo
	readCatchmentPrecipitation=precipCorrection.readCatchmentPrecipitation
	readRiverParameters=riverdata.readRiverParameters
	readLargeFarmsperHRU=management.readLargeFarmsperHRU
	readRegionalCodes=regionalization.readRegionalCodes
	readCoefficients = regionalization.readCoefficients

	@classmethod
	def readProject(cls, mayReadFromPickle, projectPickleFile, watershednamelist=[]):
		import pickle
		if mayReadFromPickle and os.path.exists(projectPickleFile):  # False and
			print('Reading project pickle...')
			project = pickle.load(open(projectPickleFile, "rb"))
		else:
			project = TProject()
			project.ReadAll(watershedidlist=watershednamelist, readGeometry=False)
			project.ReadManagement()
		return project
	def __init__(self):
		self.catchments = {}
		self.segments = {}
		self.nodes = {}
		self.watersheds = {}
		self.outlets = {}
		self.externalinlets = {}
		self.externalcatchments = {}
		self.watertransfers = {}
		self.HRUs = {}
		self.landuses = {} # value in landuse raster - key
		self.soils = {}    # value in soil raster - key
		self.landusecodes = {} # key is landuse code
		self.soilcodes = {} # key is soil code
		self.weatherdata = observations.TObservationData()
		self.mgtproj = management.Tcropmanagement(self)
		self.alternative_managements = {}
		self.pointsources=observations.TObservationData() ## monthly pointsource data
		self.waterusers = observations.TObservationData() ## monthly water usage data, ids of water users are the same as of monthly pointsources

	def readWatersheds(self,watershedtable,watershedidlist=[]): ## reading data from watershed table
		self.watersheds = {}
		## read watersheds from watersheds table
		print("Table of watersheds:{0}".format(watershedtable))
		#if watershedidlist==[]:
		#	whereclause=""
		#else:
		#	whereclause=arcpy.AddFieldDelimiters(watershedtable, settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_W"])+" in ("+",".join(map(str,watershedidlist))+")"		
		combinedlist = [b.upper() if type(b) is str else b for b in watershedidlist] ## combined id or basinname/watershedname list
		fieldList = [settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_W"],
			settings.WatershedDefinitionVars["FIELDNAME_BASINNAME"],
			settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDNAME"],
			settings.WatershedDefinitionVars["FIELDNAME_BASINNAME"],
			settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDNAME"]]
		wsht = '"{0}".{1}'.format(watershedtable[0],watershedtable[1])
		engine = settings.pg_engine()
		with engine.connect() as con:
			sqltxt='SELECT {0} FROM {1};'.format(",".join(fieldList),wsht)
			rs = con.execute(sqltxt)
			for row in rs:
				wshId,basinName,wshName,BASINNAME,WATERSHEDNAME = row
				combinedname = basinName + '/' + wshName
				if combinedlist == [] or wshId in combinedlist or combinedname.upper() in combinedlist:
					self.watersheds[wshId] = TWatershed(wshId,BASINNAME,WATERSHEDNAME)
					self.watersheds[wshId].project = self
		engine = None
		#rows=arcpy.SearchCursor(watershedtable)
		#for row in rows:
		#	wshId = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_W"])
		#	basinName = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_BASINNAME"])
		#	wshName = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDNAME"])
		#	combinedname = basinName + '/' + wshName
		#	if combinedlist == [] or wshId in combinedlist or combinedname.upper() in combinedlist:
		#		self.watersheds[wshId] = TWatershed(wshId,
		#								row.getValue(settings.WatershedDefinitionVars["FIELDNAME_BASINNAME"]),
		#								row.getValue(settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDNAME"]))
		#		self.watersheds[wshId].project = self
		#del rows

	#def CalcRiverOrder(self):
	#	d = dict()
	#	for segid,seg in self.segments.items():
	#		#seg.order = 1
	#		d[segid] = [0,1]
	#	for c in self.catchments:
	#		next = c.segment.segmentTo
	#		while next is not None:
	#			if next.order == c.segment.order:
	#		next = c.segment.segmentTo
	#		if next is not None:
	#			next.order
	#		c.segment.segmentTo.order = c.segment.order
		

	def watershedbyname(self, combinedname):
		wsh = None
		for wID, wshed in self.watersheds.items():
			if wshed.ProjectName().upper() == combinedname.upper():
				wsh = wshed
				break
		return wsh
	def maxHRUid(self):
		"""
		function returns maximal id of HRUs in project:
		"""
		result = None
		for hruid in self.HRUs:
			if result==None:
				result = hruid
			else:
				result = max(result, hruid)
		return result	
			
#	def traverse_float_catchment_tree_downstream(self, cment_origin, value):
#		def recursive_function(cment, value, cment_origin):
#			cment.totalarea+=value
#			cto=cment.catchmentTo()
#			if cto<>None:
#				recursive_function(cto,value) ## recurse to receiving catchment
#			elif cment.segment.outletTo<>None:
#				for wt in cment.segment.outletTo.transfersto:
#					recursive_function(wt.segmentTo.catchment,value*wt.multiplier) # recurse to transfers through inlets according to given multipliers			
#		recursive_function()			
#		return
	def calculateCatchmentTotalArea(self, divideAreaonTransfers=True):
		"""
		calculate total watershed area of catchments (water transfer coefficients will transfer area according to given multipliers)
		divideAreaonTransfers - if True split area proportional to fork transfer coefficients
		"""
		def AppendArea(cment,a):
			cment.totalarea+=a
			cto=cment.catchmentTo()
			if cto!=None:
				AppendArea(cto,a) ## recurse to receiving catchment
			elif cment.segment.outletTo!=None:
				for wt in cment.segment.outletTo.transfersto:
					if divideAreaonTransfers:
# recurse to transfers through inlets according to given multipliers
						AppendArea(wt.segmentTo.catchment,a*wt.multiplier) 
					else:	
## transfer total area to each transfer part						
						AppendArea(wt.segmentTo.catchment,a) 
			
			
		for cment in self.catchments.values():
			cment.totalarea=0.0
		for cment in self.catchments.values():
			a=cment.area+cment.externalarea  ## area of this catchment and its external area
			for inl in cment.segment.externalinlets:
				a+=inl.externalarea ## area of external inlets
			AppendArea(cment,a)	## recursively propagate area downstream					

								
	## read data from outlet table
	def readOutlets(self,outlettable):
		#outlets segments initialized in readCatchments
		self.outlets={}
		print("Table of outlets:{0}".format(outlettable))
		fieldList = [settings.WatershedDefinitionVars["FIELDNAME_OUTLETID"],
					settings.WatershedDefinitionVars["FIELDNAME_OUTLETNAME"]]
		wsht = '"{0}".{1}'.format(outlettable[0],outlettable[1])
		engine = settings.pg_engine()
		with engine.connect() as con:
			sqltxt='SELECT {0} FROM {1};'.format(",".join(fieldList),wsht)
			rs = con.execute(sqltxt)
			for row in rs:
				oID,OUTLETNAME = row
				self.outlets[oID] = TOutlet(oID, OUTLETNAME)
		engine = None
		#outlets segments initialized in readCatchments
		#rows=arcpy.SearchCursor(outlettable)
		#for row in rows:
		#	oID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_OUTLETID"])
		#	self.outlets[oID] = TOutlet(oID, row.getValue(settings.WatershedDefinitionVars["FIELDNAME_OUTLETNAME"]))
		#del rows

	## read catchments from catchment feature class
	def readCatchments(self,catchmentFC,catchmentsbywatershedstable,readGeometry=False):
		self.catchments={}
		self.segments={}
		print("Catchments:{0}".format(catchmentFC))
#		templayer='templayer'
#		arcpy.MakeFeatureLayer_management(catchmentFC,templayer)
#		arcpy.AddJoin_management(templayer, settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"], catchmentsbywatershedstable, settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_CW"])
#		bname1=arcpy.Describe(catchmentFC).basename
#		bname2=arcpy.Describe(catchmentsbywatershedstable).basename
#		if watershedidlist==[]:
#			whereclause=""
#		else:
#			whereclause='"'+bname2+"."+settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_CW"]+'"'+" in ("+",".join(map(str,watershedidlist))+")"
#		rows=arcpy.SearchCursor(templayer,whereclause,defcoordSyst,"",bname1+'.'+settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]) ## catchments sorted by catchmentid
		cidlist=[] ## cidlist will hold list of catchmentIDs for all watersheds in self.watersheds dictionary
		if catchmentsbywatershedstable!=None:
			for wsh in self.watersheds.values():
				wsh.catchments = []
			## read cathmentsbywatersheds table
			print("Catchments by watersheds:{0}".format(catchmentsbywatershedstable))
			fieldList = [settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_CW"],
					settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_CW"]]
			wsht = '"{0}".{1}'.format(catchmentsbywatershedstable[0],catchmentsbywatershedstable[1])
			engine = settings.pg_engine()
			with engine.connect() as con:
				sqltxt='SELECT {0} FROM {1};'.format(",".join(fieldList),wsht)
				rs = con.execute(sqltxt)
				for row in rs:
					cID,wshId = row
					if wshId in self.watersheds:
						cidlist.append(cID)
						self.watersheds[wshId].catchments.append(cID)
			engine = None
			#rows=arcpy.SearchCursor(catchmentsbywatershedstable) 
			#cidlist=[] ## cidlist will hold list of catchmentIDs for all watersheds in self.watersheds dictionary
			#for row in rows:
			#	cID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_CW"])
			#	wshId=row.getValue(settings.WatershedDefinitionVars["FIELDNAME_WATERSHEDID_CW"])
			#	if wshId in self.watersheds:
			#		cidlist.append(cID)
			#		self.watersheds[wshId].catchments.append(cID) ## temporary hold cIDs in catchment list of watershed
			#del rows
		print("Reading catchments...")
		if readGeometry:
			print("ERROR:Read geometry NOT implemented!")

		fieldList = [settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]+"::bigint",
				settings.WatershedDefinitionVars["FIELDNAME_CENTROID_X"],
				settings.WatershedDefinitionVars["FIELDNAME_CENTROID_Y"],
				settings.WatershedDefinitionVars["FIELDNAME_CENTROID_LON"],
				settings.WatershedDefinitionVars["FIELDNAME_CENTROID_LAT"],
				settings.WatershedDefinitionVars["FIELDNAME_AREA"],
				settings.WatershedDefinitionVars["FIELDNAME_FLOWTO"]+"::bigint",
				settings.WatershedDefinitionVars["FIELDNAME_OUTLETID_WT"]+"::bigint",
				settings.WatershedDefinitionVars["FIELDNAME_CATCHMENT_TYPE"]
				]
		#wsht = '"{0}".{1}'.format(catchmentFC[0],catchmentFC[1])
		wsht = PG_helper.getCompleteTableName(catchmentFC)
		engine = settings.pg_engine()
		with engine.connect() as con:
			sqltxt='SELECT {0} FROM {1};'.format(",".join(fieldList),wsht)
			rs = con.execute(sqltxt)
			for row in rs:
				cID,X,Y,LON,LAT,AREA,FLOWTOID,OUTLETID,CMENTTYPE = row
				if cID in cidlist:
					ca = TCatchment()
					self.catchments[cID] = ca
					ca.id = cID
					if readGeometry:
						ca.shape = None
					ca.centroidXY=(X,Y)
					ca.centroidLonLat=(LON,LAT)
					ca.area=AREA
					rs = TRiverSegment()
					rs.id = cID
					rs.segmentTo = FLOWTOID
					rs.catchment = ca
					ca.segment = rs
					ca.catchment_type=TCatchmentType_table(CMENTTYPE)
					self.segments[cID] = rs
					rs.outletTo = None
					if OUTLETID is not None:
						outletobj = self.outlets[OUTLETID]
						if outletobj is not None: #where outletid is not null
							outletobj.segments.append(self.catchments[cID].segment)
							rs.outletTo = outletobj

		for sid,rs in self.segments.items():
			rs.segmentTo = self.segments.get(rs.segmentTo)
		engine = None
		#rows=arcpy.SearchCursor(catchmentFC,"",defcoordSyst) 
		#if readGeometry:
		#	shapeName = arcpy.Describe(catchmentFC).shapeFieldName
		#for row in rows:
		#	cID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])
		#	## read only the catchments that belong to the watersheds in self.watershed dictionary			
		#	if cID in cidlist:
		#		#print "Catchment ID:",cID
		#		ca = TCatchment()
		#		self.catchments[cID] =  ca
		#		ca.id = cID
		#		if readGeometry:
		#			ca.shape  = arcpy.Polygon(row.getValue(shapeName).getPart())
		#		ca.centroidXY=(row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CENTROID_X"]),
		#		   row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CENTROID_Y"]))
		#		ca.centroidLonLat=(row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CENTROID_LON"]),
		#			   row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CENTROID_LAT"]))
		#		ca.area=row.getValue(settings.WatershedDefinitionVars["FIELDNAME_AREA"])
		#del rows
		print("Populating watersheds")
		if catchmentsbywatershedstable!=None:
			for wsh in self.watersheds.values():
				wsh.catchments.sort() ## sort ids of waterhsed catchments by global catchmentID to have the same local subbasin numbers
				for i in range(len(wsh.catchments)):
					cment=self.catchments[wsh.catchments[i]]
					wsh.catchments[i]=cment ## replace catchmentID with catchment object in watershed catchments list
					cment.watershed = wsh ## set the  watershed property of catchment
					cment.localsubbasinnr = i + 1 ## set the local subbasinnr (numbering from 1 !!!)

	def readRiverSegments(self,segmentFC,nodeFC,readGeometry=False):
		## read nodes feature class
		self.nodes={}
		engine = settings.pg_engine()
		if nodeFC is not None:
			SQLtxt = 'SELECT * FROM "{0}".{1}'.format(*nodeFC)
			df = PG_helper.readSqlAsTable(SQLtxt,engine=None,geomColumn="shape")
			idf=settings.WatershedDefinitionVars["FIELDNAME_NODEID"].lower()
			colNameNrMap = {name: i for i, name in enumerate(df.columns, start=1)}
			idf_i = colNameNrMap[idf]
			shape_i = colNameNrMap["shape"]
			for row in df.itertuples():
				nID = row[idf_i]
				no = TRiverNode()
				self.nodes[nID] = no
				no.id = nID
				no.shape=row[shape_i]
		#if nodeFC!=None:
		#	print("Nodes:{0}".format(nodeFC))
		#	rows=arcpy.SearchCursor(nodeFC,"",defcoordSyst)
		#	shapeName = arcpy.Describe(nodeFC).shapeFieldName
		#	for row in rows:
		#		nID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_NODEID"])
		#		no = TRiverNode()
		#		self.nodes[nID] = no
		#		no.id = nID
		#		no.shape=arcpy.PointGeometry(row.getValue(shapeName).getPart())
		#	del rows
		## read riversegments feature class
		print(f"Riversegments: {segmentFC}")
		idCf = "{0} as {1}".format(settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"].lower(),
				   settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_R"].lower())
		idSf=settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"].lower()
		NODEFROM = settings.WatershedDefinitionVars["FIELDNAME_NODEFROM"].lower()
		NODETO = settings.WatershedDefinitionVars["FIELDNAME_NODETO"].lower()
		FLOWTO = settings.WatershedDefinitionVars["FIELDNAME_FLOWTO"].lower()
		LENGTH = settings.WatershedDefinitionVars["FIELDNAME_LENGTH"].lower()
		fields=[idCf,idSf,NODEFROM,NODETO,FLOWTO,LENGTH]
		idCf_i,idSf_i,NODEFROM_i,NODETO_i,FLOWTO_i,LENGTH_i,shape_i = 1,2,3,4,5,6,7
		if readGeometry:
			fields.append("shape")
			SQLtxt = 'SELECT {2} FROM "{0}".{1}'.format(segmentFC[0],segmentFC[1], ",".join(fields))
			df = PG_helper.readSqlAsTable(SQLtxt,engine=None,geomColumn="shape")
		else:
			SQLtxt = 'SELECT {2} FROM "{0}".{1}'.format(segmentFC[0],segmentFC[1],",".join(fields))
			df = PG_helper.readSqlAsTable(SQLtxt,engine=None,geomColumn=None)
		idCf = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_R"].lower()
		for row in df.itertuples():
			cID = int(row[idCf_i])
			if cID not in self.catchments:
				continue
			rID = int(row[idSf_i])
			#rs = TRiverSegment()
			rs = self.segments[rID]
			#self.segments[rID] = rs
			#rs.id = rID
			if readGeometry:
				#rs.shape=row["shape"]
				rs.shape=row[shape_i]
			#rs.catchment = self.catchments[cID]
			#self.catchments[cID].segment = rs
			nFrom = row[NODEFROM_i]
			nTo = row[NODETO_i]
			if nFrom in self.nodes:
				rs.nodeFrom = self.nodes[nFrom]
			if nTo in self.nodes:
				rs.nodeTo = self.nodes[nTo]
			## use segmentTo variable to temporary hold segmentTo ID
			if rs.segmentTo is None:
				rs.segmentTo = self.segments.get(row[FLOWTO_i])
			rs.length = row[LENGTH_i]
		engine = None
		
		#rows=arcpy.SearchCursor(segmentFC,"",defcoordSyst)
		#if readGeometry:
		#	shapeName = arcpy.Describe(segmentFC).shapeFieldName
		#for row in rows:
		#	cID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_R"])
		### read only the river segments belonging to any one of the catchments
		#	if cID in self.catchments:
		#		rID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"])
		#		rs = TRiverSegment()
		#		self.segments[rID] = rs
		#		rs.id = rID
		#		if readGeometry:
		#			rs.shape=arcpy.Polyline(row.getValue(shapeName).getPart())
		#		rs.catchment = self.catchments[cID]
		#		self.catchments[cID].segment = rs
		#		nFrom = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_NODEFROM"])
		#		nTo = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_NODETO"])
		#		if nFrom in self.nodes:
		#			rs.nodeFrom = self.nodes[nFrom]
		#		if nTo in self.nodes:
		#			rs.nodeTo = self.nodes[nTo]
		#		## use segmentTo variable to temporary hold segmentTo ID
		#		rs.segmentTo = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_FLOWTO"])
		#		rs.length = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_LENGTH"])
		#del rows

		### set segmentto and outletto fields
		#for rs in self.segments.values():
		#	if rs.segmentTo in self.segments:
		#		rs.outletTo=None
		#		rs.segmentTo = self.segments[rs.segmentTo]
		#	elif rs.segmentTo in self.outlets:
		#		rs.outletTo = self.outlets[rs.segmentTo]
		#		rs.segmentTo=None
		#	else:
		#		rs.outletTo=None
		#		rs.segmentTo=None
		## prepare list of internal inlets
		for rs in self.segments.values():
			if rs.segmentTo!=None:
				rs.segmentTo.inlets.append(rs)
				
		### add segments to segmentlist of outlets
		#for ou in self.outlets.values():
		#	ou.segments=[]
		#for rs in self.segments.values():
		#	if rs.outletTo!=None:
		#		rs.outletTo.segments.append(rs)

	def readExternalInlets(self):
		tbl = PG_helper.getCompleteTableName(settings.CatchmentFile)
		fields=",".join([
			settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
			settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],
			settings.WatershedDefinitionVars["FIELDNAME_INFLOWAREA"],
			settings.WatershedDefinitionVars["FIELDNAME_INLETID"]])
		wherest = "where {0} is NOT null".format(settings.WatershedDefinitionVars["FIELDNAME_INFLOWAREA"])
		SQLtxt = 'SELECT {fields} FROM {tbl} {ws};'.format(tbl=tbl,fields=fields,ws=wherest)
		engine = settings.pg_engine()
		cids = set( [k for k,v in self.catchments.items()])
		with engine.connect() as con:
			rs = con.execute(SQLtxt)
			for r in rs:
				cID = r[0]
				rID = r[1]
				iID = r[3]
				# read only inlets belonging to any of the catchments
				s_inlet=settings.transBoundaryInlets.get(iID)
				if (s_inlet is not None) and (cID in cids):
					inl = TExternalInlet()
					inl.id = iID
					inl.name = s_inlet["External_WATOUT"]
					inl.externalarea=r[2]
					inl.segmentTo = self.segments[rID]
					inl.segmentTo.externalinlets.append(inl)
					self.externalinlets[iID] = inl

		engine = None

	def readExternalCatchments(self):
		self.externalcatchments = {}
		print(f"External catchments:{settings.CatchmentFile}")
		tbl = PG_helper.getCompleteTableName(settings.CatchmentFile)
		fields=",".join([
			settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
			settings.WatershedDefinitionVars["FIELDNAME_ADDEDAREA"]])
		wherest = "where {0} is NOT null".format(settings.WatershedDefinitionVars["FIELDNAME_ADDEDAREA"])
		SQLtxt = 'SELECT {fields} FROM {tbl} {ws};'.format(tbl=tbl,fields=fields,ws=wherest)
		engine = settings.pg_engine()
		with engine.connect() as con:
			rs = con.execute(SQLtxt)
			for r in rs:
				cID = r[0]
				# read only inlets belonging to any of the catchments
				if cID in self.catchments:
					ec = TExternalCatchment()
					self.externalcatchments[cID] = ec
					ec.id = cID
					ec.addedarea = r[1]
					ec.catchment = self.catchments[cID]
		engine = None
		for cment in self.catchments.values():
			## calculate additional area from external catchment parts
			cment.externalarea=sum([v.addedarea for v in self.externalcatchments.values() if v.catchment==cment]) 


	def readExternalCatchments_0(self,externalcatchmenttable):
		self.externalcatchments = {}
		print(f"External catchments:{externalcatchmenttable}")
		engine = settings.pg_engine()
		SQLtxt = 'SELECT * FROM "{0}".{1}'.format(*externalcatchmenttable)
		df = PG_helper.readSqlAsTable(SQLtxt,engine=None,geomColumn=None)
		cidf= settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_TB"].lower()
		areaf = settings.WatershedDefinitionVars["FIELDNAME_ADDEDAREA"].lower()
		cidf_i = df.columns.get_loc(cidf)+1
		areaf_i = df.columns.get_loc(areaf)+1
		print(f"External catchments: {externalcatchmenttable}")
		for row in df.itertuples():
			cID = row[cidf_i]
			## read only external catchments belonging to any of the catchments
			if cID in self.catchments:
				ec = TExternalCatchment()
				self.externalcatchments[cID] = ec
				ec.id = cID
				ec.addedarea = row[areaf_i]
				ec.catchment = self.catchments[cID]
		## update external areas of the catchments
		for cment in self.catchments.values():
			## calculate additional area from external catchment parts
			cment.externalarea=sum([v.addedarea for v in self.externalcatchments.values() if v.catchment==cment]) 

		#engine=None
		#if arcpy.Exists(externalcatchmenttable):
		#	print(f"External catchments: {externalcatchmenttable}")
		#	rows=arcpy.SearchCursor(externalcatchmenttable)
		#	for row in rows:
		#		cID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_TB"])
		#		## read only external catchments belonging to any of the catchments
		#		if cID in self.catchments:
		#			ec = TExternalCatchment()
		#			self.externalcatchments[cID] = ec
		#			ec.id = cID
		#			ec.addedarea = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_ADDEDAREA"])
		#			ec.catchment = self.catchments[cID]		
		#	## update external areas of the catchments
		#	for cment in self.catchments.values():
		#		cment.externalarea=sum([v.addedarea for v in self.externalcatchments.values() if v.catchment==cment])  ## calculate additional area from external catchment parts
		#else:
		#	print("WARNING: external catchment table {0} does not exist!".format(externalcatchmenttable))
			
	def readWaterTransfers(self,watertransfertable):
		self.watertransfers = {}
		for rs in self.segments.values():
			rs.transfersfrom = []
		for ou in self.outlets.values():
			ou.transfersto = []
		engine = settings.pg_engine()
		SQLtxt = 'SELECT * FROM "{0}".{1}'.format(*watertransfertable)
		df = PG_helper.readSqlAsTable(SQLtxt,engine=None,geomColumn=None)
		idf= settings.WatershedDefinitionVars["FIELDNAME_ID_WT"].lower()
		outidf = settings.WatershedDefinitionVars["FIELDNAME_OUTLETID_WT"].lower()
		flf = settings.WatershedDefinitionVars["FIELDNAME_FLOWTO_WT"].lower()
		mulf= settings.WatershedDefinitionVars["FIELDNAME_MULTIPLIER_WT"].lower()
		idf_i = df.columns.get_loc(idf)+1
		outidf_i = df.columns.get_loc(outidf)+1
		flf_i = df.columns.get_loc(flf)+1
		mulf_i = df.columns.get_loc(mulf)+1
		print(f"Water transfers from: {watertransfertable}")
		for row in df.itertuples():
			tID = row[idf_i]
			wt =TTransfer()
			oID = row[outidf_i]
			sID = row[flf_i]
			wt.multiplier = row[mulf_i]
			if (oID in self.outlets) and (sID in self.segments) and (wt.multiplier!=0.0):
				wt.outletFrom = self.outlets[oID]
				wt.segmentTo = self.segments[sID]
				wt.segmentTo.transfersfrom.append(wt)
				wt.outletFrom.transfersto.append(wt)
				self.watertransfers[tID] = wt
		engine = None
		#if arcpy.Exists(watertransfertable):
		#	print("Water transfers from: {watertransfertable}")
		#	rows=arcpy.SearchCursor(watertransfertable)
		#	for row in rows:
		#		tID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_ID_WT"])
		#		wt =TTransfer()
		#		oID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_OUTLETID_WT"])
		#		sID = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_FLOWTO_WT"])
		#		wt.multiplier = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_MULTIPLIER_WT"])
		#		if (oID in self.outlets) and (sID in self.segments) and (wt.multiplier!=0.0):
		#			wt.outletFrom = self.outlets[oID]
		#			wt.segmentTo = self.segments[sID]
		#			wt.segmentTo.transfersfrom.append(wt)
		#			wt.outletFrom.transfersto.append(wt)
		#			self.watertransfers[tID] = wt
		#else:
		#	print("WARNING: water transfer table {0} does not exist!".format(watertransfertable))
		
############################################################################################
## this method reads catchment polygons, river segments, nodes, watersheds, inlets and outlets from feature classes and tables
############################################################################################
	def readCatchmentInfo(self,readGeometry=False,watershedidlist=[]):
##		tick = time.clock()
		print("Reading watershed and catchment info")
	## read watersheds from watersheds table
		self.readWatersheds(settings.WatershedTableFile,watershedidlist=watershedidlist)
	## read outlets from outlet table
		self.readOutlets(settings.OutletTableFile)
	## read catchments from catchment feature class and catchmentsbywatersheds table
		self.readCatchments(settings.CatchmentFile,settings.CatchmentsByWatershedTableFile,readGeometry=readGeometry)
	## read riversegments feature class and river nodes feature class
		self.readRiverSegments(settings.RiverSegmentFile,settings.RiverNodeFile,readGeometry=readGeometry)
		self.externalinlets = {}
		for rs in self.segments.values():
			rs.externalinlets = []
	## read external inlets
		self.readExternalInlets()#settings.TransboundaryInletFile)
	## read external catchments
		self.readExternalCatchments()#settings.TransboundaryCatchmentFile)
	## read water transfers
		self.readWaterTransfers(settings.WaterTransferTable)


	def readHRU_fromraster(self,HRUraster,cellarea):
## read HRUs		
		rows=arcpy.SearchCursor(HRUraster)
		print("Reading HRUs from "+HRUraster)
		fields=arcpy.ListFields(HRUraster)
		i=1
		for row in rows:
			cid = row.getValue(fields[3].name) ## catchmentID from HRU raster
## read only hrus belonging to any of the catchments
			if cid in self.catchments:
				hru = THRU()
				hru.id = row.getValue("VALUE")
				hru.slopeclass = row.getValue(fields[4].name) ## slopeclassID from raster
				lid = row.getValue(fields[5].name) ## landuseID from raster
				sid = row.getValue(fields[6].name) ## soilID from raster
				hru.catchment = self.catchments[cid]
				if lid in self.landuses:
					hru.landuse = self.landuses[lid]
				if sid in self.soils:
					hru.soil = self.soils[sid]
				hru.area = cellarea * row.getValue("COUNT") ## HRU_AREA = CELL_COUNT*CELL_AREA
				self.HRUs[hru.id]=hru
##		print "HRU {hru.id}, WSH {WSH}, C {hru.catchment.id}, S {hru.slopeclass}, {hru.landuse.code}, {hru.soil.code}".format(hru=hru,WSH=hru.catchment.watershed.ProjectName())
			if i % 1000 == 0:
				print(i," HRUs read...")
			i+=1
		del rows

	#def readHRU_fromtxt(self,HRUfilename,cellarea):
	#	## read HRUs		
	#	print("Reading HRUs from "+HRUfilename)
	#	in_file = open(HRUfilename, "rb")
	#	reader=csv.reader(in_file,delimiter='\t')
	#	header=next(reader)
	#	i=1
	#	for line in reader:
	#		cid = int(line[3]) ## catchmentID from HRU raster
	#		## read only hrus belonging to any of the catchments
	#		if cid in self.catchments:
	#			hru = THRU()
	#			hru.id = int(line[1])
	#			hru.slopeclass = int(line[4]) ## slopeclassID from raster
	#			lid = int(line[5]) ## landuseID from raster
	#			sid = int(line[6]) ## soilID from raster
	#			hru.catchment = self.catchments[cid]
	#			if lid in self.landuses:
	#				hru.landuse = self.landuses[lid]
	#			if sid in self.soils:
	#				hru.soil = self.soils[sid]
	#			hru.area = cellarea * int(line[2]) ## HRU_AREA = CELL_COUNT*CELL_AREA
	#			self.HRUs[hru.id]=hru
	#		##		print "HRU {hru.id}, WSH {WSH}, C {hru.catchment.id}, S {hru.slopeclass}, {hru.landuse.code}, {hru.soil.code}".format(hru=hru,WSH=hru.catchment.watershed.ProjectName())
	#		if i % 10000 == 0:
	#			print(i," HRUs read...")
	#		i+=1
	#	in_file.close()		
############################################################################################
############################################################################################
############################################################################################
## this method reads HRUs from globalHRU raster
############################################################################################
	def readHRUs(self,HRUraster):
		print("Reading HRU info")
		engine = settings.pg_engine()
		#(namedArrays["c"]*sl_count+(namedArrays["sl"]))*lu_count+namedArrays["lu"])*so_count+namedArrays["so"]
		cx, cy = settings.RasterCellSize.dx,settings.RasterCellSize.dy
		cellarea = cx*cy
		ridf = "raster_id"
		sl_count = np.max([sc[2] for sc in settings.SlopeClasses])+1
		lu_count = PG_helper.getMaxValue(ridf,"landuse_swat_raster_lookup","landuse",engine)+1
		so_count = PG_helper.getMaxValue(ridf,"soil_swat_raster_lookup","soil",engine)+1
		incaidlist = list(self.catchments.keys())
		if len(incaidlist)<200:
			incaidlist = "WHERE catchmentid in ({0})".format( ",".join(map(str,incaidlist)) )
		else:
			incaidlist=""
		SQLtxt=""" WITH tbl1 as (SELECT *, mod({ridf}, {so}) as so_rid, mod(div({ridf},{so}), {lu}) as lu_rid,
						mod(div({ridf},{so_lu}), {sl}) as slopeclass, div({ridf},{so_lu_sl}) as ca_rid FROM {HRUTBL}),
		tbl5 as (SELECT tbl1.*,  ROW_NUMBER() OVER(PARTITION BY tbl1.ca_rid ORDER BY tbl1.count DESC) AS rn FROM tbl1),
		tbl2 as (SELECT p1.*,p2.swatcode as luswatcode FROM tbl5 as p1 LEFT OUTER JOIN {lulookupTBL} as p2 ON (p1.lu_rid=p2.{ridf})),
		tbl3 as (SELECT p1.*,p2.catchmentid as catchmentid FROM tbl2 as p1 LEFT OUTER JOIN {calookupTBL} as p2 ON (p1.ca_rid=p2.{ridf})),
		tbl4 as (SELECT p1.*,p2.swatcode as soswatcode FROM tbl3 as p1 LEFT OUTER JOIN {solookupTBL} as p2 ON (p1.so_rid=p2.{ridf}) ),
		filteredhrus as (SELECT *,count*{cellarea} as hruarea from tbl4 where rn=1 or count*{cellarea}>={minhruarea_ha}*10000)
		select * from filteredhrus {inlist}
		""".format(
			HRUTBL=PG_helper.getCompleteTableName(settings.HRUslopeTable),
			lulookupTBL=PG_helper.getCompleteTableName((settings.LandUse.LUvsSWATTable[0],
											   settings.LandUse.TABLENAME_RASTER_SWAT_ID_LOOKUP)),
			calookupTBL=PG_helper.getCompleteTableName((settings.CatchmentFile[0],
											   settings.CatchmentFileVars["TABLENAME_RASTER_SWAT_ID_LOOKUP"])),
			solookupTBL=PG_helper.getCompleteTableName((settings.SoilvsSWATTable[0],
											   settings.SoilFileVars["TABLENAME_RASTER_SWAT_ID_LOOKUP"])),
			sl = sl_count, lu = lu_count, so = so_count,
			so_lu=so_count*lu_count, so_lu_sl = so_count*lu_count*sl_count,
			inlist = incaidlist,
			ridf=ridf,
			cellarea=cellarea,
			minhruarea_ha=settings.HRUDefinitionVars["MinimalHruArea"]
		)
		#print(SQLtxt)
		df = PG_helper.readSqlAsTable(SQLtxt,engine=engine,geomColumn=None)
		print('SQLOK. Preparing HRUs', len(df.index))
		self.landuses, self.landusecodes={},{}
		self.soils,self.soilcodes={},{}
		prevCatch = (-1,None)
		df.sort_values(by=ridf,inplace=True)
		ridf_i = df.columns.get_loc(ridf)+1
		catchmentid_i=df.columns.get_loc("catchmentid")+1
		luswatcode_i=df.columns.get_loc("luswatcode")+1
		soswatcode_i=df.columns.get_loc("soswatcode")+1
		slopeclass_i=df.columns.get_loc("slopeclass")+1
		so_rid_i=df.columns.get_loc("so_rid")+1
		hruarea_i=df.columns.get_loc("hruarea")+1
		slope_i=df.columns.get_loc("slope")+1
		lu_rid_i = df.columns.get_loc("lu_rid")+1
		for row in df.itertuples():
			cid = int(row[catchmentid_i]) ## catchmentID from HRU raster
			## read only hrus belonging to any of the catchments
			if prevCatch[0] != cid :
				prevCatch = (cid,self.catchments.get(cid))
			if prevCatch[1] is None:
				continue
			lid = int(row[lu_rid_i])
			if self.landuses.get(lid) is None:
				lu = TLanduse(lid,row[luswatcode_i])
				self.landuses[lu.id]=lu
				self.landusecodes[lu.code]=lu
			sid = int(row[so_rid_i])
			if self.soils.get(sid) is None:
				soil = TSoil(sid,row[soswatcode_i])
				#print soil.code
				self.soils[soil.id]=soil
				self.soilcodes[soil.code]=soil
			hru = THRU()
			hru.id = int(row[ridf_i])
			hru.slopeclass = int(row[slopeclass_i]) ## slopeclassID from raster
			hru.catchment = self.catchments[cid]
			if lid in self.landuses:
				hru.landuse = self.landuses[lid]
			if sid in self.soils:
				hru.soil = self.soils[sid]
			hru.area = row[hruarea_i] ## calculated in SQL
			hru.slope = row[slope_i]
			self.HRUs[hru.id]=hru
		
		######## FOR DEBUG ONLY
		if (hasattr(settings,"DebugingOptions") and 
			hasattr(settings.DebugingOptions,"debug") and
			hasattr(settings.DebugingOptions,"oneHRU") and 
			settings.DebugingOptions.debug and settings.DebugingOptions.oneHRU):
			for cment in self.catchments.values():
				cment.HRUs = []
			oneHruLanduse = settings.DebugingOptions.oneHruLanduse if hasattr(settings.DebugingOptions,"oneHruLanduse") else "WWHT"
			oneHruSoil = settings.DebugingOptions.oneHruSoil if hasattr(settings.DebugingOptions,"oneHruSoil") else "RDg8-k2"
			for hruid, hru in list(self.HRUs.items()):
				hruOk = hru.landuse.code == oneHruLanduse and hru.soil.code == oneHruSoil
				if len(hru.catchment.HRUs)>0 or not hruOk:
					del self.HRUs[hruid]
				else:
					hru.catchment.HRUs.append(hru)
					# if True or hru.landuse.code == "WWHT":
					# 	hru.catchment.HRUs.append(hru)
					# else:
					# 	del self.HRUs[hruid]
		# END FOR DEBUG ONLY

		print("Assigning HRUs to catchments")
		## append HRUs to catchments
		for cment in self.catchments.values():
			cment.HRUs = []

		for hruid in sorted(self.HRUs.keys()): ## sorted by hruid to have same HRUnumSubbasin
				hru = self.HRUs[hruid]
				hru.catchment.HRUs.append(hru) ## add HRU to HRU list of catchment
				hru.HRUnumSubbasin = len(hru.catchment.HRUs)
		## set local HRU numbers by watersheds
		for wshed in self.watersheds.values():
			wshed.renumberHRUs()
		print("There are {0} HRUs after area filtering".format(len(self.HRUs)))
		## read catchment average elevation
		print("Reading SUB elevation from {settings.CatchmentelevationTable}")
		SQLtxt="""SELECT p1.*,p2.catchmentid as catchmentid FROM {elevTBL} as p1 LEFT OUTER JOIN {calookupTBL} as p2 
		ON (p1.raster_id=p2.raster_id);""".format(
			elevTBL=PG_helper.getCompleteTableName(settings.CatchmentelevationTable),
			calookupTBL=PG_helper.getCompleteTableName((settings.CatchmentFile[0],
											   settings.CatchmentFileVars["TABLENAME_RASTER_SWAT_ID_LOOKUP"]))
		)
		#print(SQLtxt)
		df = PG_helper.readSqlAsTable(SQLtxt,engine=engine)
		catchmentid_i = df.columns.get_loc("catchmentid")+1
		mean_i=df.columns.get_loc("mean")+1
		for row in df.itertuples():
			cid = row[catchmentid_i]
			if cid in self.catchments:
				self.catchments[cid].elevation = row[mean_i]
		## calculate total area of HRUs per subbasin
		for wshed in self.watersheds.values():
			for cment in wshed.catchments:
				cment.totHRUArea=cment.totalHRUArea()
				# calculating effective hru areas, accounting for omitted small HRUs
				for hru in cment.HRUs:
					hru.effective_area=hru.area*cment.area/cment.totHRUArea

	def printHRUinfo(self,sortby):
		print("HRUid\tWatershed\tHRUidWSHED\tCatchmentID\tSubbasinNr\tHRUidSUbbasin\tSlopeClass\tLanduse\tSoil\tArea, ha\tSlope, degr")
		if sortby.upper() == "HRU":
			for hruid in sorted(self.HRUs.keys()):
				hru=self.HRUs[hruid]
				print("{hru.id}\t{WSH}\t{hru.HRUnumWatershed}\t{hru.catchment.id}\t{hru.catchment.localsubbasinnr}\t{hru.HRUnumSubbasin}\t{hru.slopeclass}\t{hru.landuse.code}\t{hru.soil.code}\t{A:.1f}\t{hru.slope:.1f}".format(hru=hru,WSH=hru.catchment.watershed.ProjectName(),A=hru.area/10000))
		elif sortby.upper() == "CATCHMENT":
			for cid in sorted(self.catchments.keys()):
				for hru in self.catchments[cid].HRUs:
					print("{hru.id}\t{WSH}\t{hru.HRUnumWatershed}\t{hru.catchment.id}\t{hru.catchment.localsubbasinnr}\t{hru.HRUnumSubbasin}\t{hru.slopeclass}\t{hru.landuse.code}\t{hru.soil.code}\t{A:.1f}\t{hru.slope:.1f}".format(hru=hru,WSH=hru.catchment.watershed.ProjectName(),A=hru.area/10000))
		elif sortby.upper() == "WATERSHED":
			for w in self.watersheds.values():
				for c in w.catchments:
					for hru in c.HRUs:
						print("{hru.id}\t{WSH}\t{hru.HRUnumWatershed}\t{hru.catchment.id}\t{hru.catchment.localsubbasinnr}\t{hru.HRUnumSubbasin}\t{hru.slopeclass}\t{hru.landuse.code}\t{hru.soil.code}\t{A:.1f}\t{hru.slope:.1f}".format(hru=hru,WSH=hru.catchment.watershed.ProjectName(),A=hru.area/10000))
	## assigns closest weather stations to catchments 
	def AssignWeatherStations(self,observationdata): ## observationdata is object of type TObservationData
		stacount = {}
		for sta in observationdata.stations.values():
			stacount[sta.id]=sta.countObs()
			#print sta.id, stacount[sta.id]
		for wshed in self.watersheds.values():
			for cment in wshed.catchments:
				mindist = {}
				cment.weatherstations={}
				for t in observations.weatherdatatypes:
					cment.weatherstations[t]=None
					mindist[t]=1e30
				for sta in observationdata.stations.values():
					dist = (cment.centroidXY[0]-sta.x)**2+(cment.centroidXY[1]-sta.y)**2
					## find station that is closest to the catchment centroid (analysis by observation types)					
					for t in observations.weatherdatatypes:
						if t in iter(stacount[sta.id].keys()): ## if particular observation type is measured in station sta
							if dist<mindist[t]:
								mindist[t]=dist
								cment.weatherstations[t]=sta
					#print cment.weatherstations
			## making list of weather stations in watershed by type
			wshed.weatherstations={}
			for t in observations.weatherdatatypes:
				wshed.weatherstations[t]=[]
			for cment in wshed.catchments:
				for t in observations.weatherdatatypes:
					stid = cment.weatherstations[t].id
					if not(stid in wshed.weatherstations[t]):
						wshed.weatherstations[t].append(stid)

	## assigns closest wgn stations to catchments
	def AssignWgnStations(self,wgndata):
		for wshed in self.watersheds.values():
			for cment in wshed.catchments:
				mindist = 1e30
				for sta in wgndata['stations'].itertuples():
					dist = (cment.centroidXY[0] - sta.x) ** 2 + (cment.centroidXY[1] - sta.y) ** 2
					if dist<mindist:
						mindist=dist
						cment.wgnstation = sta._asdict()

	def PrintWeatherStations(self):
		for wshed in self.watersheds.values():
			for cment in wshed.catchments:
				print(wshed.ProjectName(),cment.localsubbasinnr)
				for t,st in cment.weatherstations.items():
					print(t,st.name)
	def readNodeElevation(self):
		print("Reading node elevation from ",settings.nodeElevationFile)
		fields = "node_id,from_dem"
		engine = settings.pg_engine()
		SQLtxt = "SELECT {flds} FROM {TBL};".format(flds=fields,TBL=PG_helper.getCompleteTableName(settings.nodeElevationFile))
		with engine.connect() as con:
			rs = con.execute(SQLtxt)
			for row in rs:
				node_id, from_dem = row
				self.nodes[node_id].elevation=from_dem
		engine=None
		#rows=arcpy.SearchCursor(settings.nodeElevationFile)
		#for row in rows:
		#	node_id=row.getValue(settings.WatershedDefinitionVars["FIELDNAME_NODEID"])
		#	if node_id in self.nodes:
		#		self.nodes[node_id].elevation=row.getValue("RASTERVALU")
	## Reads TProject object -catchments, hrus, weatherdata							
	def ReadAll(self,readGeometry=False,watershedidlist=[]):
		self.catchments = {}
		self.segments = {}
		self.nodes = {}
		self.watersheds = {}
		self.outlets = {}
		self.externalinlets = {}
		self.externalcatchments = {}
		tick = datetime.datetime.now()
		self.readCatchmentInfo(readGeometry=readGeometry,watershedidlist=watershedidlist) ## read user defined catchments, river segments, watersheds, outlets, inlets
		self.calculateCatchmentTotalArea()
#		for cment in self.catchments.itervalues():
#			print cment.id,cment.area,cment.totalarea
		print(f"Catchment info:{datetime.datetime.now()-tick}")
		self.readHRUs(settings.globalHRUraster)
		print(f"HRU: {datetime.datetime.now()-tick}")
		self.weatherdata.ReadFromFile(settings.WEATHER_DATA)
		self.wgndata=wgndata.Read(settings.WGN_DATA)
		self.weatherstationLatLon()
		print(f"METEO READ: {datetime.datetime.now()-tick}")
		self.AssignWeatherStations(self.weatherdata)
		self.AssignWgnStations(self.wgndata)
		print(f"METEO ASSIGNED: {datetime.datetime.now()-tick}")
		self.readDrainage(settings.Drainage.HRUDRAINAGE_TABLE)
		self.readAtmosphericDeposition(settings.AtmDep.TableShapes)
		self.readBufferStrips(settings.BufferZone.Table_STAT_BY_CATCHMENTS)
		self.readNodeElevation()
		self.readHRUcounties()
		self.readLakeReservoirInfo(settings.reservoirsEnabled)
		self.readCatchmentPrecipitation()
		self.readRiverParameters()
		precipCorrection.readStationAnnualPrecipitation(self)
		if hasattr(settings.LargeFarms,'Active') and settings.LargeFarms.Active:
			self.readLargeFarmsperHRU()
		self.readRegionalCodes()
		self.readCoefficients()
		pointsources.ReadPointSourceIDs(self)
		if os.path.exists(settings.PS_MONTHLY_FILE):
			print("Reading monthly point source data from ", settings.PS_MONTHLY_FILE)
			self.pointsources.ReadFromFile(settings.PS_MONTHLY_FILE)
		if os.path.exists(settings.WUS_FILE):
			print("Reading water usage data from ", settings.WUS_FILE)
			self.waterusers.ReadFromFile(settings.WUS_FILE)
		print(f"READALL:{datetime.datetime.now()-tick}")
		##project.printHRUinfo("WATERSHED")

	def readHRUcounties(self):
		cellarea = settings.RasterCellSize.dx*settings.RasterCellSize.dy
		for hru in self.HRUs.values():
			hru.county_area_fractions = {}
		engine = settings.pg_engine()
		SQLtxt="SELECT * FROM {TBL};".format(TBL=PG_helper.getCompleteTableName((
			settings.Counties.TableShapes[0],settings.Counties.TABLENAME_RASTER_ID_LOOKUP)))
		#print(SQLtxt)
		df = PG_helper.readSqlAsTable(SQLtxt,engine=engine,geomColumn=None)
		countyfield = dict(zip(np.array(df[settings.Counties.FIELDNAME_RASTER_ID]),
						 np.array(df[settings.Counties.IDField])))
		with engine.connect() as con:
			SQLtxt="SELECT * FROM {TBL};".format(TBL=PG_helper.getCompleteTableName(settings.Counties.countiesHRUArea))
			rs = con.execute(SQLtxt)
			for row in rs:
				hid,cid,area = row
				H = self.HRUs.get(hid)
				if H is not None:
					cc = countyfield.get(cid)
					H.county_area_fractions[cc]=cellarea * area/ H.area
		engine = None
		#SQLtxt="SELECT * FROM {TBL};".format(TBL=PG_helper.getCompleteTableName(settings.Counties.countiesHRUArea))
		#df = PG_helper.readSqlAsTable(SQLtxt,engine=engine,geomColumn=None)

		#if os.path.exists(settings.countiesHRUtxt):
		#	print("Reading HRU counties from "+settings.countiesHRUtxt)
		#	##lokkup table - value county raster versus county id
		#	cx = int(arcpy.GetRasterProperties_management(settings.globalHRUraster, "CELLSIZEX").getOutput(0))
		#	cy = int(arcpy.GetRasterProperties_management(settings.globalHRUraster, "CELLSIZEY").getOutput(0))
		#	cellarea = cx * cy
		#	for hru in self.HRUs.values():
		#		hru.county_area_fractions = {}
		#	rows=arcpy.SearchCursor(settings.Counties.raster)
		#	clok={}
		#	for row in rows:
		#		clok[row.VALUE]=row.getValue(settings.Counties.IDField)
		#	del rows
		#	in_file = open(settings.countiesHRUtxt, "rb")
		#	reader=csv.reader(in_file,delimiter='\t')
		#	header=next(reader)
		#	for line in reader:
		#		hid = int(line[3])
		#		cid = int(line[4])
		#		if (hid in self.HRUs) and (cid in clok):
		#			self.HRUs[hid].county_area_fractions[clok[cid]] = cellarea * int(line[2])/ self.HRUs[hid].area  ## hru.are must be assigned before!!!!!
		#			#print hid, self.HRUs[hid].county_area_fractions[clok[cid]]
		#			#self.HRUs[hid].countyid = clok[cid] ##  					
		#	in_file.close()					
		#else:
		#	print("WARNING hru county file does not exist!")
		#	## set default dummy county id, one county per Hru with area equal to full hru.area
		#	for hru in self.HRUs.values():
		#		hru.county_area_fractions = {-1:1.0}
		#	return None

	def ReadManagement(self):
		self.mgtproj.readFromDB()
		## put default cropmanagement object for all HRUs
		for hru in self.HRUs.values():
			hru.cropmanagement = self.mgtproj
		lup.ReadLupFractions(self) ## reading lup update fraction can only be called after mgtproj.readfromdb!

	def SetWatershedsDependencies(self):
		for wsh in self.watersheds.values():
			wsh.Successors=[]
		for wsh in self.watersheds.values():
			wsh.Predecessors=list(wsh.getDependencies())
			for pwsh in wsh.Predecessors:
				pwsh.Successors.append(wsh)

	def weatherstationLatLon(self):
		"""
		calculates latitude and longitude of weather stations
		"""
		transf=settings.CoordSyst().LKS_to_WGS
		for sta in self.weatherdata.stations.values():
			#(sta.longitude, sta.latitude)=gdbtools.ConvertCoords((sta.x,sta.y),defcoordSyst,config.srWGS84)
			(sta.longitude, sta.latitude)=transf(sta.x,sta.y)

			
def CalculateCatchmentCentroidsAndArea():
		print("Calculate catchment centroids and areas")
		SQL_centroid_area="""
ALTER TABLE "{schema}".{table} 
    DROP COLUMN IF EXISTS {x_col},
    DROP COLUMN IF EXISTS {y_col},
    DROP COLUMN IF EXISTS {lon_col},
    DROP COLUMN IF EXISTS {lat_col},
    DROP COLUMN IF EXISTS {area_col};

ALTER TABLE "{schema}".{table} 
    ADD COLUMN {x_col} double precision,
    ADD COLUMN {y_col} double precision,
    ADD COLUMN {lon_col} double precision,
    ADD COLUMN {lat_col} double precision,
    ADD COLUMN {area_col} double precision;

WITH centroids AS (
        SELECT {id_col} as id,ST_centroid("{geom_col}") as coords, ST_Area("{geom_col}") as {area_col} From "{schema}".{table}
     ),
     centroids_wgs AS (
        SELECT id, coords, ST_Transform(coords,4326) as wgs, {area_col} From centroids
     ),
     centroids_all as (
        SELECT  id, ST_X(wgs) as {lon_col}, ST_Y(wgs) as {lat_col}, ST_X(coords) as {x_col}, ST_Y(coords) as {y_col},{area_col} FROM centroids_wgs
     )
UPDATE "{schema}".{table} SET ({x_col}, {y_col},{lat_col},{lon_col},{area_col}) =
    (SELECT {x_col}, {y_col},{lat_col},{lon_col},{area_col} FROM centroids_all
     WHERE "{schema}".{table}.{id_col} = centroids_all.id);
"""
		SQL_centroid_area_params = {
			"schema":settings.CatchmentFile[0],
			"table":settings.CatchmentFile[1],#"catchments",
			"id_col":settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
			"x_col":settings.WatershedDefinitionVars["FIELDNAME_CENTROID_X"],
			"y_col":settings.WatershedDefinitionVars["FIELDNAME_CENTROID_Y"],
			"lat_col":settings.WatershedDefinitionVars["FIELDNAME_CENTROID_LAT"],
			"lon_col":settings.WatershedDefinitionVars["FIELDNAME_CENTROID_LON"],
			"area_col":settings.WatershedDefinitionVars["FIELDNAME_AREA"],
			"geom_col":"shape"}
		sqltxt= SQL_centroid_area.format(**SQL_centroid_area_params)
		engine = settings.pg_engine() #"catchmentData")
		with engine.connect() as con:
			rs = con.execute(sqltxt)
		engine=None
		print("Ready: Calculate catchment centroids and areas")

def CalculateSegmentLength():
		print("Calculate river segment lengths")
		SQL_length="""
ALTER TABLE "{schema}".{table} DROP COLUMN IF EXISTS "{length_col}";
ALTER TABLE "{schema}".{table} ADD COLUMN "{length_col}" double precision;
WITH ltable AS (
        SELECT {id_col} as id, ST_Length( {geom_col}) as l From "{schema}".{table}
     )
UPDATE "{schema}".{table} SET ("length") =
    (SELECT l FROM ltable
     WHERE "{schema}".{table}.{id_col} = ltable.id);
"""
		#SQL_length_params = {"table":"riversegments","id_col":"segmentID","length_col":"length","geom_col":"shape"}
		SQL_length_params = {
			"schema":settings.RiverSegmentFile[0],
			"table":settings.RiverSegmentFile[1],
			"id_col":"segmentID","length_col":"length","geom_col":"shape"}
		sqltxt= SQL_length.format(**SQL_length_params)
		engine = settings.pg_engine()#"LTSWAT.catchmentData")
		with engine.connect() as con:
			rs = con.execute(sqltxt)
		engine=None
		print("Ready: Calculate river segment lengths")
#		fields=arcpy.ListFields(settings.RiverSegmentFile)
#		fnames = [f.name.upper() for f in fields]		
#		if not settings.WatershedDefinitionVars["FIELDNAME_LENGTH"].upper() in fnames:
#			arcpy.AddField_management(settings.RiverSegmentFile,settings.WatershedDefinitionVars["FIELDNAME_LENGTH"],"DOUBLE","#","#","#","#","NULLABLE","NON_REQUIRED","#")
### segment lengths
#		arcpy.CalculateField_management(settings.RiverSegmentFile,settings.WatershedDefinitionVars["FIELDNAME_LENGTH"],"!SHAPE.LENGTH!","PYTHON","#")		

def AddSegmentFirstLastPoints():
	print("Start: add segment first and last points")
	engine = settings.pg_engine()
	maxid = PG_helper.getMaxValue(settings.WatershedDefinitionVars["FIELDNAME_RIVERSEGMENTID"],settings.RiverSegmentFile[1],settings.RiverSegmentFile[0],engine)+1
	segTBL = PG_helper.getCompleteTableName(settings.RiverSegmentFile)
	nodeTBL=PG_helper.getCompleteTableName(settings.RiverNodeFile)
	sqltxt="""
	ALTER TABLE {segTBL} DROP COLUMN IF EXISTS nodefrom,DROP COLUMN IF EXISTS nodeto;
	ALTER TABLE {segTBL} ADD COLUMN nodefrom integer,  ADD COLUMN nodeto integer;
	UPDATE {segTBL} SET nodefrom = segmentid;
	UPDATE {segTBL} SET nodeto = segmentid+{maxid} where {f2_fn}<0;
	UPDATE {segTBL} SET nodeto = {f2_fn} where {f2_fn}>-1;

	DROP TABLE IF EXISTS {nodeTBL};
	CREATE TABLE {nodeTBL} as
	SELECT segmentid as node_id,ST_StartPoint(ST_GeometryN(ST_LineMerge(pp.shape),1)) as shape FROM {segTBL} as pp;
	ALTER TABLE {nodeTBL} ADD PRIMARY KEY (node_id);

	INSERT INTO {nodeTBL} 
	SELECT segmentid+{maxid} as node_id,ST_EndPoint(ST_GeometryN(ST_LineMerge(pp.shape),1)) as shape FROM {segTBL} as pp where pp.{f2_fn}<0;
	"""
	sqltxt = sqltxt.format(segTBL=segTBL,nodeTBL=nodeTBL,maxid=maxid,f2_fn=settings.WatershedDefinitionVars["FIELDNAME_FLOWTO"])
	PG_helper.executeSQL(sqltxt,engine)
	engine = None
	print("Ready: add segment first and last points")

def PrepareFineCatchmentsByWatershed():
	engine = settings.pg_engine()
	mapTBL = PG_helper.getCompleteTableName(settings.MapCoarseFine)
	coarseCW = PG_helper.getCompleteTableName(settings.CoarseCatchmByWshed)
	fineCW = PG_helper.getCompleteTableName(settings.CatchmentsByWatershedTableFile)
	sqltxt="""
	DROP TABLE IF EXISTS {fineCW};
	CREATE TABLE {fineCW} as 
	SELECT p1.fine_id as catchmentid,p2.watershedid as watershedid FROM 
	{mapTBL} as p1 LEFT OUTER JOIN {coarseCW} as p2
	ON (p1.coarse_id = p2.catchmentid);
	ALTER TABLE {fineCW} ADD PRIMARY KEY (catchmentid);
	"""
	sqltxt = sqltxt.format(mapTBL=mapTBL,coarseCW=coarseCW,fineCW=fineCW)
	PG_helper.executeSQL(sqltxt,engine)
	engine = None

