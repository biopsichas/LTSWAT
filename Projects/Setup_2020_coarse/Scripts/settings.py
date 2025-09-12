import sys, os
from enum import Enum, unique
from collections import namedtuple
# MAINPATH_SETTINGS is for determination of LIBRARY_PATH, it is assumed to be two directories up from position of settings.py file
# MAINPATH should be changed to main directory of modelling system
# the lines below sets MAINPATH to be two directories up from position of settings.py file, this is the default
MAINPATH_SETTINGS = os.path.abspath(os.path.split(__file__)[0]+"\\..\\..\\..\\")+"/"
# in case settings.py is placed in different folder, absolute path should be given:

## subdirectory name of setup
SETUPDIRNAME = os.path.basename(os.path.abspath(os.path.split(__file__)[0]+"\\.."))  #"Setup_2020_coarse"
## library path of python files either in Lib/py 
LIBRARYPATH = MAINPATH_SETTINGS+"Lib/py"
swatplus_editor_source=MAINPATH_SETTINGS + "Lib/swatplus.editor"
swatplus_datasets=swatplus_editor_source+"/release/build/swatplus_datasets.sqlite"
sys.path.append(os.path.abspath(LIBRARYPATH))

print(f"LIBRARY PATH: {LIBRARYPATH}")
print(f"SWATPLUS.EDITOR PATH: {swatplus_editor_source}")

class DebugingOptions :
	debug = False
	oneHRU = True
	output = {'daily':['channel_sd','reservoir', 'aquifer','lsunit_nb','lsunit_wb','lsunit_ls' ],
	'yearly':[]}
	PGDBhost_h_internal = "192.168.15.108" #hestia cloud
	PGDBhost = "localhost"
	
class RoutingUnitData:
	useRoutingUnits= True

projectPickleFile = None

# variables to define simulation period, names and meanings as described in SWAT manual chapter about file.cio
# here information about forecast period is also included
SimulationPeriod = {"IYR":2017, "NBYR":7, "IDAF":1, "IDAL":365, "NYSKIP":0, "IPRINT":1, "FCSTYR":0, "FCSTDAY":0, "FCSTCYCLES":0}
#SimulationPeriod = {"IYR":1994, "NBYR":1, "IDAF":1, "IDAL":365, "NYSKIP":0, "IPRINT":1, "FCSTYR":0, "FCSTDAY":0, "FCSTCYCLES":0}
Output = {
	#'daily':['channel_sd','reservoir', 'aquifer','lsunit_nb','lsunit_wb','lsunit_ls','lsunit_pw' ],
	#,'hru_nb','hru_wb','hru_pw','hru_ls', "ru"],
	'yearly':['hru_wb','hru_nb','hru_ls','hru_pw','channel_sd','reservoir', 'aquifer','lsunit_nb','lsunit_wb','lsunit_ls','lsunit_pw','ru', 'recall','basin_nb'],
	#'yearly':['basin_nb'],
    #'avann':['basin_wb', 'basin_nb', 'basin_ls', 'basin_pw', 'basin_aqu', 'basin_res', 'basin_cha', 'basin_sd_cha', 'basin_psc',
	#		'lsunit_wb', 'lsunit_nb', 'lsunit_ls', 'lsunit_pw',
	#		'hru_wb', 'hru_nb', 'hru_ls', 'hru_pw',
	#		'channel_sd', 'aquifer', 'reservoir', 'recall', 'hyd', 'ru'] # for SWAT+ Check
    #'avann':['hru_nb'],
}

if ("DebugingOptions" in locals() and 
	hasattr(DebugingOptions,"debug") and
			hasattr(DebugingOptions,"output") and 
			DebugingOptions.debug):
	Output["daily"].extend( DebugingOptions.output["daily"] )
	Output["yearly"].extend( DebugingOptions.output["yearly"] )


## main coordinate system
#defcoordSystTxt = "PROJCS['LKS_1994_Lithuania_TM',GEOGCS['GCS_LKS_1994',DATUM['D_Lithuania_1994',SPHEROID['GRS_1980',6378137.0,298.257222101]],PRIMEM['Greenwich',0.0],UNIT['Degree',0.0174532925199433]],PROJECTION['Transverse_Mercator'],PARAMETER['False_Easting',500000.0],PARAMETER['False_Northing',0.0],PARAMETER['Central_Meridian',24.0],PARAMETER['Scale_Factor',0.9998],PARAMETER['Latitude_Of_Origin',0.0],UNIT['Meter',1.0]];-5122000 -10000100 10000;-100000 10000;-100000 10000;0.001;0.001;0.001;IsHighPrecision"
class CoordSyst:
	LKS94_Lithuania_TM_Txt = "PROJCS['LKS_1994_Lithuania_TM',GEOGCS['GCS_LKS_1994',DATUM['D_Lithuania_1994',SPHEROID['GRS_1980',6378137.0,298.257222101]],PRIMEM['Greenwich',0.0],UNIT['Degree',0.0174532925199433]],PROJECTION['Transverse_Mercator'],PARAMETER['False_Easting',500000.0],PARAMETER['False_Northing',0.0],PARAMETER['Central_Meridian',24.0],PARAMETER['Scale_Factor',0.9998],PARAMETER['Latitude_Of_Origin',0.0],UNIT['Meter',1.0]];-5122000 -10000100 10000;-100000 10000;-100000 10000;0.001;0.001;0.001;IsHighPrecision"
	LKS94_Lithuania_TM=3346
	DefaultProj = LKS94_Lithuania_TM
	WGS_84_Txt = "GEOGCS['GCS_WGS_1984',DATUM['D_WGS_1984',SPHEROID['WGS_1984',6378137.0,298.257223563]],PRIMEM['Greenwich',0.0],UNIT['Degree',0.0174532925199433]];-400 -400 1000000000;-100000 10000;-100000 10000;8.98315284119521E-09;0.001;0.001;IsHighPrecision"
	WGS_84=4326
	def __init__(self):
		from pyproj import CRS, Transformer
		self.CRS_LKS = CRS("EPSG:{0}".format(CoordSyst.LKS94_Lithuania_TM))
		self.CRS_WGS = CRS("EPSG:{0}".format(CoordSyst.WGS_84))
		self.LKS_to_WGS=Transformer.from_crs(self.CRS_LKS, self.CRS_WGS,always_xy=True).transform
		self.WGS_to_LKS=Transformer.from_crs(self.CRS_WGS, self.CRS_LKS,always_xy=True).transform

#########################################################################################
# Directories
#########################################################################################
# Project ROOT Directory (including trailing backslash!)
projectDir = MAINPATH_SETTINGS+"Projects/"+SETUPDIRNAME+"/"
# root path (including trailing backslash!) of watershed setups
setupsDir = projectDir+"Watersheds"+"\\"

defaultCaseSubDir="default"
defaultPGDB="LTSWAT2020_coarse"
PGPort = 5440 #5433 #5432
PGDBhost = "localhost"
### DATABASE connection
def pg_engine(databseName=defaultPGDB):
	from sqlalchemy import create_engine
	return create_engine(r"postgresql+psycopg2://postgres:@{2}:{1}/{0}".format(databseName,PGPort,PGDBhost))

def OGR_pgdataset(databseName=defaultPGDB):
	return r"PG: dbname={0} host={2} port={1} user=postgres".format(databseName,PGPort,PGDBhost)

#########################################################################################
#########################################################################################
################################
## root path for external model setup data
##############################
dataDir = MAINPATH_SETTINGS+'Data\\'

## processed data path common both for coarse and fine setups
commonDataDir = projectDir+'..\\Setup_2020_common\\Data\\'
## processed data path for setup (coarse or fine) related data
setupDataDir = projectDir + "Data\\"

#########################################################################################
# DEM data
#########################################################################################
## raster of DEM used for preparation of SWAT setups should be entered here
## This raster should contain one raster band with Z values of topography
RCellSize = namedtuple('RCellSize', ['dx', 'dy'])
RasterCellSize = RCellSize(dx=5,dy=5)
DEMFile = dataDir+"DEM\\dem_5m"
## raster of topography slope, it will be calculated by the script automatically
##SlopeFile=projectDir+"Data/DEM/slope"
SlopeFile = commonDataDir+"Rasters\\slope_5m.tif"
## list of slopes (in percent rise!) used for defining slope classes
## list should contain list containing ranges of slope classes and class number
##SlopeClasses=[[0.0,2.0,1],[2.0,5.0,2],[5.0,99999,3]] ##[[startvalue1, endvalue1, classnumber1],...]
##SlopeClasses=[(0.0,4.0,1),(4.0,99999,2)] ##[[startvalue1, endvalue1, classnumber1],...]
SlopeClasses = [(4.0, 99999, 2), (0.0, 4.0, 1)] ##[[startvalue1, endvalue1, classnumber1],...]
#######################################################################
## slope class raster file that will be prepared for classification of HRUs
slopeClassRaster = commonDataDir+"Rasters\\slopeclasses.tif"


#########################################################################################
# LANDUSE geospatial data
class LandUse:
	FIELDNAME_LANDUSENAME_LU="lucode"	## variable containing name of the field that contains landuse name in landuse file
	FIELDNAME_LANDUSENAME_RM="globalcode"## variable containing name of the field that contains landuse name in the remap table
	FIELDNAME_SWATLUNAME="swatcode"	## variable containing name of the field that contains SWAT landuse (crop or urban 4 character ID) name in the remap table
	TABLENAME_RASTER_SWAT_ID_SHAPES="landuse_raster_ID_Field_shape" # THESE ARE OUTPUTS
	TABLENAME_RASTER_SWAT_ID_LOOKUP="landuse_swat_raster_lookup"  # THESE ARE OUTPUTS
	FIELDNAME_RASTER_ID="raster_id"

	TABLENAME_RASTER_LUGROUPS_ID_LOOKUP="landusegroup_raster_lookup" 
	FIELDNAME_LUGROUPNAME="luclass"
	FIELDNAME_LUGROUPLOOKUP="swat_id" # WHERE IS THAT?

	Raster=commonDataDir+"Rasters\\LUraster.tif"
	LUvsSWATTable = ("landuse", "globallookup2022")
	# LUvsSWATTable = ("landuse", "globallookup")
	# TableShapes = ("landuse", "landuse")
	TableShapes = ("preproc", "union") # shape files are stored here
	RasterFile_VAT = ("hru_helper_tables","luraster_vat") # maybe temporal
#########################################################################################
#########################################################################################

#########################################################################################
# SOIL geospatial data
#########################################################################################
## feature class containing POLYGON data about soil classes
SoilFile = ("soil","union")
##SoilFile=setupDataDir+"/Soil/soil.gdb/soilbySWATCODE"
## this file should contain at least following attributes
## 1. Soil class name (string) - soil class name
########################################
## table of classification remapping soil to SWAT usersoil table entries
SoilvsSWATTable = ("soil","globallookup")
#################################
#######################################################################
##soil raster file that will be prepared for classification of HRUs
SoilRasterFile = commonDataDir+"Rasters\\soilraster.tif"
###########
SoilFileVars = {
"FIELDNAME_SOILNAME_SO":"SoilCode",	##variable containing name of the field that contains soil class name in soil feature class
"FIELDNAME_SOILNAME_RM":"DetailedCode",	##variable containing name of the field that contains soil class name in the remap table
"FIELDNAME_SWATSOILNAME":"SWATCODE",	## variable containing name of the field that contains SWAT soil name in the remap table
"TABLENAME_RASTER_SWAT_ID_SHAPES":"soil_raster_ID_Field_shape",
"TABLENAME_RASTER_SWAT_ID_LOOKUP":"soil_swat_raster_lookup",
"FIELDNAME_RASTER_ID":"raster_id"
}
#########################################################################################
#########################################################################################

#########################################################################################
# Subbasin and watershed definition
#########################################################################################
##Input data for fully automated model preparation process consists of 3 geospatial files (SHP files) and 4 supplemental tables:
## 1.	Catchments (polygons).
## 2.	River segments (lines).
## 3.	River nodes (points).
## 4.	Table of rivers.
## 5.	Table of watersheds (SWAT setups).
## 6.	Table of catchments by watershed
## 7.	Table of outlets
## 8.    Table of water transfers

## Subbasins should fill all modeling domain (Lithuania territory). They should not overlap, boundaries of neighbouring catchments should topologically
## correspond to each other (requirement is fulfilled for existing raw data). Each subbasin should correspond only one river segment.
## Catchment file should contain at least following attributes:
## 1.CatchmentID (integer)- unique catchment identifier
## 2.	Area (double) - area of catchment in m2 (auto-calculated).
## One entity of the file should correspond to one SUBBASIN
CatchmentFile = ("catchments","catchments")
class TCatchmentType_table(Enum):
	undef=0
	hasChannelOnly=1
	hasChannelAndReservoir=2
	hasReservoirOnly=3
	hasNoChannelAndReservoir = 4
#######################################################################
## raster file containing spatially ditributed catchment IDs that will be prepared for classification of HRUs
CatchmentIDRaster =  setupDataDir+"Rasters\\cmentIDraster.tif"
CatchmentFileVars = {
"FIELDNAME_CATCHMENTID":"catchmentid",	## variable 
"TABLENAME_RASTER_SWAT_ID_SHAPES":"catch_raster_id_shape",
"TABLENAME_RASTER_SWAT_ID_LOOKUP":"catch_raster_lookup",
"FIELDNAME_RASTER_ID":"raster_id"
}
## River segments should start and end at nodes. Rivers should be split at catchment boundaries. Only one node could be placed at each particular river confluence or splitting point.
## River segment file should contain at least flowing attributes:
## 1.	RiverSegmentID (integer) - unique river segment identifier. Same as corresponding catchmentID.
## 2.	catchmentID (integer) - catchment ID for catchment that contains the river segment
## 3.	nodeFrom (integer) - id of node from which the segment starts (upstream)
## 4.	nodeTo (integer) - id of node at which the segment ends (downstream)
## 5.	FlowTo (integer) - RiverSegmentID of the receiving river segment or outlet ID in case segment flow is out of the domain.
## 6. 	RiverID (integer) - id of river in the supplemental rivers table.
## 7.	Length(double) - length of segment in m (auto-calculated)
RiverSegmentFile = ("catchments","riversegments")
## River node file should contain at least flowing attributes:
## 1.	NodeID (integer) - unique node identifier
RiverNodeFile = ("catchments","nodes")
## Table of rivers should contain:
## 1.	RiverID (integer) - unique ID for river
## 2.	RiverName (string) - river name
RiverTableFile = ("catchments","rivers")
## Table of watersheds should contain:
## 1.	WatershedID (integer) - unique watershed (SWAT setup ID)
## 2.	BasinName (string) - Basin name to which watershed belongs
## 3.	WatershedName (string) - watershed name
WatershedTableFile = ("catchments","watersheds")
## Table of maping fine catchments to coarse should contain:
## 1. fine_id
## 2. coarse_id
MapCoarseFine=("catchments","map_coarse_fine")
## Table of coarse catchments by watershed should contain:
## 1.	watershedid (integer)
## 2.	catchmentid (integer)
CoarseCatchmByWshed=("catchments","coarse_catchm_wshed")

## Table of fine catchments by watershed is used for specifying which subbasins belong to which watersheds. Subbasins of each particular watershed
## should form the geometrically connected single part polygon
## this tables must contain:
## 1.	watershedid (integer)
## 2.	catchmentid (integer)
CatchmentsByWatershedTableFile = ("catchments","catchm_wshed")

## Table of outlets should contain:
## 1.	OutletID (integer) (outlet IDs should be different from any river segment IDs)
## 2.	OutletName (string)
OutletTableFile = ("catchments","outlets")
## table of transboundaryinlets
## 1.	inletID (integer) (inlet IDs should be different from any river segment IDs)
## 2.	inletName (string)
## 3.	segmentID (integer) (segment ID to which inlet flows)
TransboundaryInletFile = ("catchments","inlets")
## table of transboundary settings
## 1.	catchmentID (integer) (cathmentID with transboundary contribution)
## 3.	AddedArea (double) (area in km^2 of catchment located outside the domain (transboundary)
TransboundaryCatchmentFile = ("catchments","transboundary")

## table for water transfers between outlet and another segments
WaterTransferTable = ("catchments","watertransfer")
## table should contain
## 1. transferID (integer) (unique transfer ID) (could coincide with OBJECTID field)
## 2. outletID (integer) (outlet ID from which water is transferred)
## 3. FlowTo (integer) (RiverSegmentID of the receiving river segment)
## 4. Multiplier (double) coefficient by which amount of transferred water in outlet is multiplied

WatershedDefinitionVars = {
"FIELDNAME_CATCHMENTID_C":"catchmentid", 	## fieldname for catchmentID used in catchment file
"FIELDNAME_CATCHMENTID_R":"catchmentid", 	## fieldname for catchmentID used in river segment file
"FIELDNAME_CATCHMENTID_CW":"catchmentid", 	## fieldname for catchmentID used in catchments by watershed file
"FIELDNAME_CATCHMENTID_TB":"catchmentid", 	## fieldname for catchmentID used in transboundary catchment file
"FIELDNAME_CATCHMENT_TYPE":"type",			## fieldname for catchmentID used in transboundary catchment file
"FIELDNAME_RIVERSEGMENTID":"segmentid",		## fieldname for RiverSegmentID used in river segment file
"FIELDNAME_AREA":"AREA", 					## fieldname for area used in catchment file
"FIELDNAME_CENTROID_X":"X",					## fieldname for centroid X coordinate in catchment file
"FIELDNAME_CENTROID_Y":"Y",					## fieldname for centroid Y coordinate in catchment file
"FIELDNAME_CENTROID_LON":"LON",				## fieldname for centroid longitude in catchment file
"FIELDNAME_CENTROID_LAT":"LAT",				## fieldname for centroid latitude in catchment file
"FIELDNAME_NODEID":"node_id", 				## fieldname for nodeID used in nodcatchmentDatae file
"FIELDNAME_NODEFROM":"nodefrom", 			## fieldname for nodeFrom used in river segment file
"FIELDNAME_NODETO":"nodeto", 				## fieldname for nodeTo used in river segment file
"FIELDNAME_FLOWTO":"flowto", 				## fieldname for flowTo used in river segment file
"FIELDNAME_FLOWTO_IL":"flowto",				## fieldname for RiverSegmentID used in transboundary inletfile
"FIELDNAME_LENGTH":"LENGTH", 				## fieldname for length used in river segment file
"FIELDNAME_RIVERID":"riverID", 				## fieldname for riverID used in river file
"FIELDNAME_RIVERNAME":"riverName",			## fieldname for riverName used in river file
"FIELDNAME_WATERSHEDID_W":"watershedID",	## fieldname for WatershedID used in watershed file
"FIELDNAME_WATERSHEDID_CW":"watershedID",	## fieldname for WatershedID used in catchments by watershed file
"FIELDNAME_BASINNAME":"BasinName",			## fieldname for BasinName used in watershed file
"FIELDNAME_WATERSHEDNAME":"watershedName",	## fieldname for WatershedName used in watershed file
"FIELDNAME_OUTLETID":"id",					## fieldname for OutletID used in outlet file
"FIELDNAME_OUTLETNAME":"OutletName",		## fieldname for Outletname used in outlet file
"FIELDNAME_INLETID":"Inletid",				## fieldname for InletID used in inlet file
"FIELDNAME_ADDEDAREA":"AddedArea",			## fieldname for transboundary added area of Catchment in km^2
"FIELDNAME_INFLOWAREA":"inflowarea",
"FIELDNAME_INLETNAME":"InletName",			## fieldname for Inletname used in inlet file
"FIELDNAME_OUTLETID_WT":"outletid",			## fieldname for OutletID used in water transfer file
"FIELDNAME_FLOWTO_WT":"flowTo",				## fieldname for FlowTo used in water transfer file
"FIELDNAME_MULTIPLIER_WT":"Multiplier",		## fieldname for multiplier used in water transfer file
"FIELDNAME_ID_WT":"id"						## fieldname for IDin water transfer file
}

##  HRU definition variables
#TODO: replace hru variables by HRUData
class HRUData:
	globalHRUraster = setupDataDir+"Rasters\\globalhru.tif" # global HRU raster that will be prepared by HRU definition script
	globalHRUraster_filtered = setupDataDir+"Rasters\\hrufiltered.tif" # global HRU raster with small (by area) HRUs removed
	CatchmentelevationTable = ("hru","catchelev") # table where mean elevation of each of the catchments are stored
	HRUslopeTable = ("hru","hruslopes")
	RaterIdLookup=("hru","hru_rater_id_lookup")
	LUfield_RaterIdLookup="lu"
	LUIDfield_RaterIdLookup="lu_rid"
	Soilfield_RaterIdLookup="so"
	SoilIDfield_RaterIdLookup="so_rid"
	CatchIDfield_RaterIdLookup="catch"
	SlopeIDfield_RaterIdLookup="sl_rid"
	Areafield_RaterIdLookup="count" # raster cell count
	MinimalHruArea = 5.0 ## Minimal HRU area in hectares


## global HRU raster that will be prepared by HRU definition script
globalHRUraster = setupDataDir+"Rasters\\globalhru.tif"
## global HRU raster with small (by area) HRUs removed
globalHRUraster_filtered = setupDataDir+"Rasters\\hrufiltered.tif"
## table where mean slope of each of the globalHRUs are stored
HRUslopeTable = ("hru","hruslopes")
## table where mean elevation of each of the catchments are stored
CatchmentelevationTable = ("hru","catchelev")
## ------------------
HRUDefinitionVars = {
 "MinimalHruArea":5.0 ## Minimal HRU area in hectares
#"MinimalHruArea":20.0 ## Minimal HRU area in hectares
}

#########################################################################################
## weather data == Meteo data in PAICSWAT format
## 2 tab delimited text files should be present one with extension .sta that contains station coordinates and names and
## one with extension .txt that contains daily measurements of meteorological parameters (both files should be in the same directory and have the same basename)
## columns of .sta file are: ID	Name	X	Y (ID - station integer ID, Name - station name, x,y - station coordinates)
## coordinates must be in coordinate system defined by variable defcoordSystTxt
## columss of .txt file are: Station	Date	T	Tmin	Tmax	Prec	W10	RHUM	Solar (Station - stationID corresponding to ID in .sta file,
## DATE - DATE IN yyyy.mm.dd format, T, Tmin,Tmax - daily average, minimal and maximal temperatures, Prec - daily precipitation amount, W10 - daily average wind speed at 10m , RelHum - daily average relative humidity, SOlar - daily amount of solar radiation)
## temperatures are in degC, Precipitation in mm/day, wind in m/s, relative humidity in %, solar radiation in MJ/m2/day
#########################################################################################
WEATHER_DATA = commonDataDir+r"Observations\weatherdata_preprocessed.txt"
# Discharge measurement data in PAICSWAT format
Q_DATA = commonDataDir+r"Observations\qobs.txt"
## table where discharge station correspondance to catchments will be stored
## the fields of this table are
##  catchmentID - identifier of catchment to which station belongs
##  stationID - identifier of measurement station (as given in .sta file)
##	staarea represents area of station given in .sta file (km^2)
##	modarea_dn represents total area at outflow of modelling catchment (km^2)
##	modarea_up represents total area at inflow of modelling catchment (km^2)
##	modarea represents total area at [interpolated] position of station on a main channel (modarea_up<=modarea<=modarea_dn)
Q_STATIONS_CATCHMENTS = ('calibration','qobs_catchments') #projectDir+"Obs/obs.gdb/qobs_catchments"
## table where manual overrides of automatic station assignments to cacthments are stored
## the fields of this table mut be:
## stationid LONG - identifier of measurement station
## catchmentID LONG- identifier of catchment to which station should be assigned (if Null then no override of catchmentID takes place)
## modarea DOUBLE - station area to assign (if NULL the automaticly calculated area will be used)
## is_reservoir LONG - flag that controls whether to use results of SWAT before the reservoir in particular catchment (if 0 - the use reach results, if NULL then use reservoir results for catchments containing reservoirs)
Q_STATIONS_MANUAL = ('calibration','qobs_catchments_manual')  #projectDir+"Obs/obs.gdb/qobs_catchments_manual"
# Water quality measurement data in PAICSWAT format
WQ_DATA = commonDataDir+r"Observations\wqobs.txt"
## table where water quality station correspondance to catchments will be stored
## fields are the same as for Q_STATIONS_CATCHMENTS
WQ_STATIONS_CATCHMENTS = ('calibration','wqobs_catchments') #projectDir+"Obs/obs.gdb/wqobs_catchments"
## table where manual overrides of automatic station assignments to cacthments are stored for WQ stations
## fields the same as for Q_STATIONS_MANUAL
WQ_STATIONS_MANUAL = ('calibration','wqobs_catchments_manual') #projectDir+"Obs/obs.gdb/wqobs_catchments_manual"

OBS_FIELD_STAID="stationID" ## field representing stationID
OBS_FIELD_STANAME="name"    ## field representing station name

## root directory of PAICSWAT for the project
PAICSWAT_ROOT = projectDir+"PAICSWAT"
PAICSWAT_INI = PAICSWAT_ROOT + "\\" + "paicswat.ini"

# weather generator data in sta/txt format
WGN_DATA = commonDataDir+r"Observations\wgn.txt"

### forecast generator table for CST file must be in MSAccess format it must contain field ID, that corresponds to station ID in WEATHER_DATA file, structure must be the same as WGN table
#CST_TABLE = {"DB":SWAT_DB_FILE, "Table":"CST_User", "StationIDField":"STATIONID"}
### usersoil table must be in MSAccess format it must contain soil name field SNAM
#USERSOIL_TABLE = {"DB":SWAT_DB_FILE, "Table":"usersoilLT"}
### crop table must be in MSAccess format it must contain crop abbreviatione field CPNM
#CROP_TABLE = {"DB":SWAT_DB_FILE, "Table":"crop"}
### urban table must be in MSAccess format it must contain abbreviation field URBNAME
#URBAN_TABLE = {"DB":SWAT_DB_FILE, "Table":"urban"}
### 4 digit code for plant from CROP_TABLE in urban territories
#URBAN_PLANT_CODE = "WPAS"
### fertilizer table in SWAT format must be in MSAccess format it must contain crop abbreviatione field IFNUM
#FERT_TABLE = {"DB":SWAT_DB_FILE, "Table":"fert"}
### tillage table in SWAT format
#TILL_TABLE = {"DB":SWAT_DB_FILE, "Table":"till"}

class SWAT2012DB:
	## weather generator input table must be in MSAccess format it must contain field ID, that corresponds to station ID in WEATHER_DATA file
	WGN_TABLE = ("swat2012", "wgen_user", "STATIONID")
	## forecast generator table for CST file must be in MSAccess format it must contain field ID, that corresponds to station ID in WEATHER_DATA file, structure must be the same as WGN table
	CST_TABLE = ("swat2012", "CST_User", "STATIONID")
	## usersoil table must be in MSAccess format it must contain soil name field SNAM
	USERSOIL_TABLE = ("swat2012", "usersoilLT")
	## crop table must be in MSAccess format it must contain crop abbreviatione field CPNM
	CROP_TABLE = ("swat2012", "crop")
	## urban table must be in MSAccess format it must contain abbreviation field URBNAME
	URBAN_TABLE = ("swat2012", "urban")
	## 4 digit code for plant from CROP_TABLE in urban territories
	URBAN_PLANT_CODE = "WPAS"
	## fertilizer table in SWAT format must be in MSAccess format it must contain crop abbreviatione field IFNUM
	FERT_TABLE = ("swat2012", "fert")
	## tillage table in SWAT format
	TILL_TABLE = ("swat2012", "till")

class ManagementTables:
	PLANT_TABLE=("management","plant_plt")
	URBAN_TABLE = ("management", "urban_urb")
	CN_TABLE=("management","cntable_lum")



# default values of coefficients
defaultCoefficients = [
("V", "codes_bsn", "pet", 2), ## method of potential evapotranspiration (2 - Hargreaves)
("V", "parameters_bsn", "dorm_hr", 3.0),  ## dormancy time threshold (tuned for dormancy approx equal to end October - end february)
("V", "codes_bsn", "rte_cha", 0), ## channel routing type
#("V", "HRU", "DEP_IMP", 3100.0),     ### depth to impervious surface
#("R", "MGT1", "CN2", 0.0),            ### start value of CN2 from hydgrp and landuse == default value of CN2 parameter based on sol.hygrp and crop.CN2A,CN2B,CN2C,CN2D or urban.CN2A,CN2B,CN2C,CN2D fields
#("R", "SOL", "SOL_AWC", 0.0),       ## default value of AWC - soil expert
#("R", "SOL", "SOL_BD", 0.0),        ## default value of BD - soil expert
#("R", "SOL", "SOL_K", 0.0),         ## default value of K - soil expert
## number of days to reach target storage from current reservoir storage, 
## it seems that this parameter is relevant also for IRESCO==0 and regulates 
## the rate of outflow from reservoir if V>RES_EVOL, I put it to 1 to simulate previous behaviour -
## outflow of all of excess water that exceeds RES_EVOL
#("V", "RES", "NDTARGR", 1.0),
]
#########################################################################################
# TILE DRAINAGE DATA
#########################################################################################
#MELIORATION_DATA_FILE = setupDataDir+"MeliorationDB/MEL_DR10LT.gdb/melior_dissolved"  ## polygon feature class containing data about status of melioration
#MELIORATION_DATA_FILE = ("MEL_DR10LT", "melior_dissolved")
##MELIORATION_DATA_FILE=setupDataDir+"MeliorationDB/MEL_DR10LT.gdb/melior_p_LKS94"  ## polygon feature class containing data about status of melioration
#MELIORATION_FIELDNAME_TYPE = 'TIPAS' ## fieldname of MELIORATION_DATA_FILE conatining status
#MELIORATION_ALLOWED_TYPES = ['D'] ## list of values in MELIORATION_FIELDNAME_TYPE that correspond to active drainage
#DrainageVars = {
#"DDRAIN":1100.0,					## depth to subsurface drains [mm]
#"TDRAIN":24.0,					   ## time to drain soil to FC (base!)
#"GDRAIN":24.0,					   ## drain tile lag
#"LIMREL":0.05,						## maximal part of HRU that is drained to activate hru drainage
#"TABLENAME_DRAINAGE_ID_SHAPES":"drainage_raster_id_shape",
#"TABLENAME_RASTER_DRAINAGE_ID_LOOKUP":"drainage_raster_lookup",
#"FIELDNAME_RASTER_ID":"raster_id"
#}
#DRAINAGE_RASTER = projectDir+"GIS/drainage"  ## filename of raster that will contain drainage data
#DRAINAGE_RASTER = projectDir+"GIS/drainage.tif"
#HRUDRAINAGE_TABLE = projectDir+"GIS/hru.gdb/hrudrainage" ## filename of table where to store drainage data for each hru
#HRUDRAINAGE_TABLE = ("hru","hrudrainage")
#HRUDRAINAGE_TABLEtxt = projectDir+"GIS/hrudrainage.txt" ## substitute for HRUDRAINAGE_TABLE in text format
### constant values for SDR parameters
#SDR = {
#"RE":15.0,              ## effective radius of drains
#"SDRAIN":{"A":24000 ,"B":19000,"C":16000,"D":13000},               ## distance between two drain tubes dependent on hydgrp
#"DRAIN_CO":20.0,        ##  daily drainage coefficient
#"PC": 1.042,              ## pump capacity
#"LATKSATF":1.0,
#"SSTMAXD":10.0
#}
class Drainage:
	# TableShapes = ("mel_dr10lt", "melioration")
	TableShapes = ("mel_dr10lt", "melioration2022")
	FIELDNAME_TYPE = 'GKODAS'
	MELIORATION_ALLOWED_TYPES = ['hm0']
	DDRAIN=1100.0					## depth to subsurface drains [mm]
	TDRAIN=24.0					   ## time to drain soil to FC (base!)
	GDRAIN=24.0					   ## drain tile lag
	LIMREL=0.05						## maximal part of HRU that is drained to activate hru drainage
	TABLENAME_DRAINAGE_ID_SHAPES="drainage_raster_id_shape" # output
	TABLENAME_RASTER_DRAINAGE_ID_LOOKUP="drainage_raster_lookup" # output
	FIELDNAME_RASTER_ID="raster_id"
	raster = commonDataDir+"Rasters\\drainage.tif"
	HRUDRAINAGE_TABLE = ("hru","hrudrainage") # output
	HRUDRAINAGE_TABLEtxt = projectDir+"GIS/hrudrainage.txt" # output
	SDR = {
		"RE":15.0,              ## effective radius of drains
		"SDRAIN":{"A":24000 ,"B":19000,"C":16000,"D":13000},               ## distance between two drain tubes dependent on hydgrp
		"DRAIN_CO":20.0,        ##  daily drainage coefficient
		"PC": 1.042,              ## pump capacity
		"LATKSATF":1.0,
		"SSTMAXD":10.0
	}


#########################################################################################
# ATMOSPHERIC DEPOSITION DATA
#########################################################################################
#ATMDEP_POLYGONS = setupDataDir+"AtmosphericDeposition/deposition.gdb/fishnet" ## polygon feature class representing atmospheric deposition
#ATMDEP_POLYGONS = ("deposition","fishnet")
#ATMDEP_VARS = {
# "FN_NH4_dry":"NH4_dry",  ## fieldname containing dry deposition values of ammonia (mgN/m^2/year)
# "FN_NH4_wet":"NH4_wet",  ## fieldname containing wet deposition values of ammonia (mgN/m^2/year)
# "FN_NO3_dry":"NO3_dry",  ## fieldname containing dry deposition values of nitrate (mgN/m^2/year)
# "FN_NO3_wet":"NO3_wet",  ## fieldname containing wet deposition values of nitrate (mgN/m^2/year)
# "FN_precip":"precipitation",  ## fieldname containing precipitation values (as used for calculation of wet deposition) (mm/year)
# "FN_area":"Shape_Area"	## fieldname containing shape area in m^2
#}
#ATMDEP_BY_CATCHMENTS = projectDir+"GIS/hru.gdb/atmdepCatchm"  ## polygon feature class where atmospheric deposition by catchments will be stored
#ATMDEP_BY_CATCHMENTS = ("hru","atmdepCatchm")
class AtmDep:
	FN_NH4_dry = "NH4_dry"
	FN_NH4_wet = "NH4_wet"
	FN_NO3_dry = "NO3_dry"
	FN_NO3_wet = "NO3_wet"
	FN_precip = "precipitation"
	FN_area = "shape_area"
	Table_BY_CATCHMENTS = ("hru","atmdep_catchm") # output
	TableShapes = ("atm_deposition","atmdep2022")
	# TableShapes = ("atm_deposition","atmdep2018")
#########################################################################################
# BUFFER ZONE DATA
#########################################################################################
###BUFFERZONES_POLYGONS=setupDataDir+"SZNS_DR10LT/SZNS_DR10LT.gdb/VAND_JUOST_AZ_LKS94" ## polygons feature class representing buffer zones
#BUFFERZONES_POLYGONS = setupDataDir+"Bufferstrips/Bufferstrips.gdb/polygons" ## polygons feature class representing buffer zones
#BUFFERZONES_BY_CATCHMENTS = projectDir+"GIS/hru.gdb/buffzonesCatchm" ## feature class for storing intersection of buffer zones with catchments
#BUFFERZONES_STATISTICS_BY_CATCHMENTS = projectDir+"GIS/hru.gdb/buffzonesStat" ## table for storing summary statistics about lengths and areas of buffer strip polygons by catchments
#BUFFERZONES_COEFFICIENT = 0.05 ## coefficient by which to multiply average width of buffer zones to calculate FILTERW parameter
#FILTERSTRIP_USE_VFSI = False ## parametr regulating implementation of buffer strips False -FILTERW, True - VFSI through .ops file
class BufferZone:
	COEFFICIENT = 0.05
	FILTERSTRIP_USE_VFSI = False
	TableShapes = ("bufferstrips","polygons") # input
	Table_BY_CATCHMENTS = ("hru","buffzones_catchm") # output
	Table_STAT_BY_CATCHMENTS = ("hru","buffzones_stat")  # output
	FN_area="Shape_Area"
	FN_length="Shape_Length"
#########################################################################################
# Data for administrative counties
#########################################################################################
#countiesFC = setupDataDir+"Counties/counties.shp" ## polygonal feature class containing administrative county boundaries
#countiesIDField = "KODAS"  ## field name of integer county identifier
#countiesraster = projectDir+"GIS/landuse/counties" ## raster of county identifiers
#countiesHRU = projectDir+"GIS/landuse/combi_cohru" ## raster where counties per hru is stored
#countiesHRUtxt = projectDir+"GIS/landuse/combi_cohru.txt" ## raster txt attributes for speeding things up where counties per hru is stored
class Counties:
	IDField = "kodas"
	TableShapes = ("counties","counties")
	raster=commonDataDir+"Rasters\\counties.tif"
	HRUraster=setupDataDir+"Rasters\\combi_cohru.tif"
	TABLENAME_SHAPES4RASTER="counties_code_raster_id_shape"
	TABLENAME_RASTER_ID_LOOKUP="counties_raster_lookup"
	FIELDNAME_RASTER_ID="raster_id"
	countiesHRUArea = ("counties","hru_co_area")

## link of transboundary inlet id to time-series in Q_DATA and WQ_DATA
## for each inlet:
## inletID
## QStation - station number of observations for this inlet (from Q_DATA)
## WQStation - station number of observations for this inlet (from WQ_DATA)
## External_WATOUT-watout.dat file for taking modelling outflow from Belorus, if blank or non-existent then use measurements
externalInflowDir = MAINPATH_SETTINGS+"Projects/"+"SetupBY/"
inflowFromBelarus = False
if inflowFromBelarus:
	external_Nemunas = externalInflowDir+"Watersheds/Nemunas/Nemunas/SWAT/default/watout.dat"
	external_Neris = externalInflowDir+"Watersheds/Nemunas/Neris/SWAT/default/watout.dat"
else:
	external_Nemunas = ""
	external_Neris = ""

transBoundaryInlets = {
1:{"QStation":19, "WQStation":1, "External_WATOUT":"external_Nemunas.txt"},
2:{"QStation":28, "WQStation":43, "External_WATOUT":"external_Neris.txt"}
}



## variables that define river parameter calculation
nodeElevationFile = ("hru","node_elevation")
RiverSlopeBounds = (0.0001, 0.1) ## minimal and maximal allowable river slope

## files and parameters for river width determination from GDR10LT hidro_l layer - used only as alternative
riverBuffer1File = ("rivers","buffer_20")
riverBuffer1 = 20 ## size in meters of buffer aroung river segments
## hidro_l layer of GDR10LT database
#riverGDR=setupDataDir+"GDR/GDR10LT.gdb/HIDRO_L"
#riverIntersect1File=projectDir+"GIS/riverParam.gdb/hidro_l_intersect" ## line feature class where intersection of hidro_l lines with segment polygon buffers will be stored
#gdr10_widthFieldname="PLOTIS"

## polygon layer of GDR10LT
RiversPolygons = ("rivers","gdr10lt_plotai")
## table where river width from GDR will be stored
#riverWidthGDR_table = projectDir+"GIS/riverParam.gdb/riverWidth"
riverWidthGDR_table = ("rivers","river_width")
fieldnameWidth = "width" ## fieldname for storing river width
## feature class to store gdr intersection with caachments
GDRintersectCatchments = ("rivers","gri_water_catchments")

## data from flood project
## polygons of rivers from flood project
riverFPPolygons = ("rivers","polygon")
## river depth grid
riverDepthGrid = dataDir+"DEM\\bath_5m.tif"
## placeholder where river polygon intersection with catchment will be stored
riverPolyCatchmentIntersect = ("rivers","riverpolyIntersectCatchm")
## polygon feature class where buffered polygons around river segments will be stored
riverBuffer2File = ("rivers","buffer250")
riverBuffer2 = 250 ## size in meters of buffer aroung river segments
## table where depths of river segments will be stored
segmentDepthTable = ("rivers","segment_depth")

## polyline feature class of Manning coefficients
ManningCoefFile = ("rivers","manning")
fieldNameManningCoef = "n" ## fieldname of ManningCoefFile representing Mannig coefficient
## table where Manning coefficients for river segments will be stored
segmentManningtable = ("rivers","segmentManningCoef")

riverDefaults = {
"defaultWidth":5.0, ## default river width
"defaultDepth":2.0, ## default river depth
"defaultManningCoef":0.03 ##default Manning coefficient
}


## variables for fertilizer calculations
#FERT_DB = projectDir+"Data/FertCalcData.mdb" # access database containing fertilizer calculation lookup tables
#PLANTFERT_TABLE = {"DB":FERT_DB, "Table":"Plant_Data"} ## table storing SWAT_ID	Plant_Name	Method	Std_yield	N_Demand	P_Demand	Preplant_N	Preplant_P
#LIVESTOCK_TABLE = {"DB":FERT_DB, "Table":"livestock_Data"} ## table storing kodas livestock_units agricultural_area (ha)
#ADMINREGIONS_TABLE = {"DB":FERT_DB, "Table":"region_relation"} ## table storing relation of counties to higher level administrative regions
#PLANNEDYIELD_TABLE = {"DB":FERT_DB, "Table":"yield_data"}  ## table storing planned yield by county and crop
## variables for management practices
#PLANTMGT_TABLE = {"DB":FERT_DB, "Table":"PlantMNGPractices"} ## table storing management practices for swat landuse codes
#PLANTLUCLASSES_TABLE = {"DB":FERT_DB, "Table":"Plants_LUclass"} ## table storing landuse classes for each plant (and related parameters, PHUInitial etc.)
#PLANTMGT_TABLE = {"DB":FERT_DB, "Table":"PlantMNG"} ## table storing management practices for swat landuses
## variable storing possible alternative management practices that could be applied on the per HRU basis
##ALTERNATIVE_MANAGEMENTS = 
class Fert:
	PLANTFERT = ("fert","plant_data")
	# LIVESTOCK = ("management","livestock_data")
	# LIVESTOCK = ("management","livestock_data2022")
	LIVESTOCK = ("management","livestock_data_v2024")
	#ADMINREGIONS = ("fert","region_relation")
	# PLANNEDYIELD = ("management","yield_data")
	# PLANNEDYIELD = ("management","yield_data_up2022")
	PLANNEDYIELD = ("management","yield_data_v2024")
	PLANTLUCLASSES = ("fert","plants_luclass")
	PLANTMGT = ("management","plantmng")
	LANDUSEPROPS = ("management","landuse_properties")


#landusegroupraster = projectDir+"GIS/Landuse/lugroups" ## raster that will contain distribution of landuse groups (agricultural,forest,barren,pasture,wetland,water,urban)
#lugroupbycountyraster = projectDir+"GIS/Landuse/lugrcounty" ## raster that will contain landuse groups by counties
landusegroupraster = setupDataDir+"Rasters\\lugroups.tif"
lugroupbycountyraster = setupDataDir+"Rasters\\lugrcounty.tif"
lugroupbycountyAreas = ("counties","lugroup_by_county_areas")
lugroupbycountyrasterTxt = projectDir+"GIS/Landuse/lugrcounty.txt" ## txt for speed-up raster that will contain landuse groups by counties
## string identifiers for lu groups
groupCodeAgriculture = "AGRICULTURAL"
groupCodePasture = "PASTURE"
groupCodeForest = "FOREST"
groupCodeUrban = "URBAN"
groupCodeWetland = "WETLAND"
groupCodeBarren="BARREN"
groupCodeWater="WATER"

agriculturalgroups = [groupCodeAgriculture, groupCodePasture] ## list of lu groups for agricultural land calculations and fertilization
#mineralFertilizertable = projectDir+"GIS/hru.gdb/fertilizer"
#COUNTY_LIVESTOCK_DENSITY_TABLE = projectDir + "GIS/Landuse/livestock.dbf"
## management variables
management_vars = {
"past_bioinit" : 5000.0,       # initial biomass on pastures (kg/ha)
"past_phu_init" : 1.0,           # heat units to bring pastures to maturity (chosen larger than typical heat units per year to not mature the grass!)
"frst_bioinit" : 100000.0,     # initial biomass on forests (kg/ha)
"frst_phu_init" : 0.0,           # fraction of phu units for forest at the beginning of simulation (must be put to 0 to avoid  problems during first year)
"leaf_frac_veg_forest": 0.25,         #  (equivalent to BIO_LEAF of SWAT2012)
"leaf_frac_veg_pasture": 0.5,         #  (equivalent to BIO_LEAF of SWAT2012)
"harveff_pasture": 0.3,   # harvest efficiency for pastures
"ID_MineralN" : 'nitr',            # name of elemental nitrogen fertilizer from fert table in  SWAT+ table fertilizer_frt
"ID_MineralP" : 'phos',            # name of elemental phosphorus fertilizer from fert table in SWAT+ table fertilizer_frt
"ID_Manure" : 'manure',             # id pf manure fertilizer from fert table in SWAT_Db (this fertilizer should have 1.0 units of total nitrogen!)
"chem_app": "inject", # default chemical application name for fertilizers in SWAT+ table chem_app_obs, can be oerriden by value_s columns of plantmng table
"harvopname":"grain1", # default harvest operation name in SWAT+ table harv_ops, can be overriden by value_s columns of plantmng table
"mowingopname":"grass_mulch", # default harvest operation name for hay mowing in SWAT+ table harv_ops, can be overriden by value_s columns of plantmng table
"ID_Tillage":('stubbre','deepplow', 'fallplow', 'rowcult'), ## tillage names for 4 predefined tillage types corresponding to tillage fields in SWAT+ tillage_til table
"wetl_bioinit":20000.0,         ##  default biomass (kg/ha)	 on wetlands
"wetl_phu_init" : 1.0,           # heat units to bring wetlands to maturity (chosen larger than typical heat units per year to not mature the trees!)
"cn_default":{'cn_a':62,'cn_b':73,'cn_c':81,'cn_d':84},
"default_urban_runoff":'buildup_washoff',
"lum_default_ov_mann": 'convtill_nores',
"lum_default_cons_prac": 'up_down_slope'
}
# calibrated fertilizer amounts
# TODO when calibrating check calibrated values of 2014
fertilizers = {
	'nitr':{'min_n':0.8,'min_p':0.0,'org_n':0.0,'org_p':0.0,'nh3_n':0.0},
	'phos':{'min_n':0.0,'min_p':1.0,'org_n':0.0,'org_p':0.0,'nh3_n':0.0},
	# manure fertilizer for standart animal unit (SGV)
	'manure':{'min_n':0.3,'min_p':0.051,'org_n':0.7,'org_p':0.119,'nh3_n':0.99},
}
tillages = {
	'stubbre':{'mix_eff':0.15,'mix_dp':120,'rough':20,'ridge_ht':0,'ridge_sp':0},
	'deepplow':{'mix_eff':0.7,'mix_dp':225,'rough':15,'ridge_ht':0,'ridge_sp':0},
	'rowcult':{'mix_eff':0.25,'mix_dp':25,'rough':15,'ridge_ht':0,'ridge_sp':0},
	'fallplow':{'mix_eff':0.95,'mix_dp':150,'rough':75,'ridge_ht':0,'ridge_sp':0},
}
harvestoperations = {
	"grain1": {"harv_typ":"grain","harv_idx":0, "harv_eff":1.0, "harv_bm_min":0.0}
}
###
### polygon feature class of "large farms" (crop declaration dissolved by VALDOS_NR (property ID), property size>500 ha)
#largefarmsFC = setupDataDir+"LandUse/landuse.gdb/large_farms"
#largefarmsFC = ("landuse","large_farms")
### raster of "large  farms"
#largefarmsraster = projectDir+"GIS/landuse/rlargefarms"
#largefarmsraster = projectDir+"GIS/landuse/rlargefarms.tif"
### raster storing information of large farms per each hru
#hrulargefarms = projectDir+"GIS/landuse/hrufarms"
#hrulargefarms = projectDir+"GIS/landuse/hrufarms.tif"
#hrulargefarms_txt = projectDir+"GIS/landuse/hrufarms.txt" ## the same as hrulargefarms just for speed up
class LargeFarms:
	TableShape=("landuse","large_farms") # NO NEW TABLE!!!???
	Raster=commonDataDir+"Rasters\\rlargefarms.tif"
	HRURaster=setupDataDir+"Rasters\\hrufarms.tif"
	FIELDNAME_IDField="objectid"## variable containing name of the field that contains SWAT landuse (crop or urban 4 character ID) name in the remap table
	TABLENAME_RASTER_ID_SHAPES="large_farms_raster_id_shape"
	TABLENAME_RASTER_ID_LOOKUP="large_farms_raster_lookup"
	FIELDNAME_RASTER_ID="raster_id"
	TABLE_BY_HRU=("hru","hru_large_farms") # NO NEW TABLE!!!???
	FertilizerCoef = 1.2

### fertilizer regional coefficients
#fertilizerRegionalCoefficients = projectDir+"Data/FertCoeff/FertCoeff.shp"
#fertilizerRegionalCoefficients = ("fert","fertcoeff")
#fieldname_fertcoeff = "FertCoeff" ## fieldname of fertilizerRegionalCoefficients containing regional multiplication coefficients of fertilization
#fertCoefByCatchments = projectDir+"GIS/hru.gdb/fertCoefByCatchm"
#fertCoefByCatchments = ("hru","fertCoefByCatchm")
#largefarmFertilizerCoef = 1.2 ## coefficient by which to multiply fertilizer amount in "large farms"
### [calibrated] multiplication factor for  mineral fertilizer amount 
#fertilizer_calibration_coefficient = 1.0

class Fertilizer:
	TableShape=("fert","fertcoeff")
	TableCoeffByCatchments = ("hru","fertCoefByCatchm")
	calibration_coefficient = 1.0
	Field_fertCoeff = "FertCoeff"
	#LargeFarmCoef = 1.2

## overrides for automatically derived calibration/validation periods
## this variable is a dict by station id each value is a two entry dict: 'cal' for calibration,
# 'val' for validation periods (each of them could be omitted), entries for 'cal' and 'val' is a list of 2 entry
## tuples, defining start and end of part of period
#example: 
#calval_periods_wq = {
#66:{'cal':[((1999,1,1,0,0),(2004,12,31,0,0))], # stationid 66, 'cal' consists of 1 period: 1999/1/1 to 2004/12/31
#    'val':[((1997,1,1,0,0),(1998,12,31,0,0)),((2005,1,1,0,0),(2006,12,31,0,0))] # 'val' consists of 2 periods 1997/1/1 to 1998/12/31 and 2005/1/1 to 2006/12/31
#   }
#}
calval_periods_q = {}
calval_periods_wq = {}


## forest parameters
#FORESTBIOMASS_TABLE = {"DB":FERT_DB, "Table":"Forest_biomass"} ## table storing initial tree biomasses per each tree landuse
FORESTBIOMASS_TABLE = ("fert", "Forest_biomass")

### groundwater initial nutrient concentrations by landuse group
## initial concentration (mg/l) of nitrate in shallow aquifer (GW_Conc.xls...)
GW_ConcN = {
groupCodeAgriculture:2.50,
groupCodePasture:1.15,
groupCodeForest:1.12,
groupCodeUrban:3.8
}
## concentration (mg/l) of soluble phosphorus in shallow aquifer (GW_Conc.xls...)
GW_ConcP = {
groupCodeAgriculture:0.02,
groupCodePasture:0.05,
groupCodeForest:0.06,
groupCodeUrban:0.04
}

## variables for reservoirs and lakes
# name of combined feature class containing reservoir and lake data
# this feature class must contain at least following attributes
# 1.-4. Attributes  representing reservoir and lake surfaces and volumes:
#Snpl (RES_PSA)- Plotas prie normalaus vandens lygio // Reservoir surface area when the reservoir is filled to the principal spillway (ha)
#Savl (RES_ESA)- Plotas prie auksciausio vandens lygio // Reservoir surface when the reservoir is filled to the emergency spillway (ha)
#Vnpl (RES_PVOL)- Turis prie normalaus vandens lygio // Volume of water needed to fill the reservoir to the principal spillway (1000 m3)
#Vavl (RES_EVOL)- Turis prie auksciausio vandens lygio // Volume of water needed to fill the reservoir to the emergency spillway (1000m3)
# if value of Snpl is zero, it is assumed that for a particular polygon those values are not given
# 5. Average depth of lake/reservoir (gylis). If it is zero, it is assumed, taht average depth is not given
# 6. Shape_area - area of polygon in m^2
class LakesReserv:
	#TableShapes=("catchmentData","lakes_reserv")
	TableShapes=("catchments","lakes_reserv")
	Field_RES_PSA="Snpl" #Area at normal water level (ha)
	Field_RES_ESA="Savl" #Area at highest water levev (ha)
	Field_RES_PVOL="Vnpl" #Volume at normal water level (1000 m3) (ONE THOUSAND m^3!!!!!!)
	Field_RES_EVOL="Vavl" #Volume at highest water level (1000 m3) (ONE THOUSAND m^3!!!!!!)
	Field_Depth="gylis" # average depth of lake/reservoir (m)
	Field_Area="Shape_area" # polygon area in m^2
	Field_TotArea="totarea" # polygon area in m^2 before spliting by catchment
	ReservoirOverrides=None # commonDataDir+'/reservoirs/reservoir_override.txt'

#reservoirlakefc = setupDataDir+"Lakes&Reservoirs/lakeresr.shp"
#lakes_reser
#reservoirlakeFields = {
# "RES_PSA":"Snpl", #Area at normal water level (ha)
# "RES_ESA":"Savl", #Area at highest water levev (ha)
# "RES_PVOL":"Vnpl", #Volume at normal water level (1000 m3) (ONE THOUSAND m^3!!!!!!)
# "RES_EVOL":"Vavl", #Volume at highest water level (1000 m3) (ONE THOUSAND m^3!!!!!!)
# "Depth":"gylis", # average depth of lake/reservoir (m)
# "Area":"Shape_area" # polygon area in m^2
#}
## feature class of lakes and reservoirs intersected by subbasin polygons
lakesreservoirsbycatchments = ("hru","lakesreservoirs")
reservoirParams = {
 "Default_depth":3.0,   ## default depth of reservoirs (used for volume calculations if volumes are not given)
 "Default_waterlevel_range":0.3,  ## default difference between highest and normal waterlevel (used for highest volume calculations if not given)
 "Minimal_outflow":0.1, ## minimal outflow modulus of reservoir in mm/day, actual flow will be calculated by multiplying it with watershed area
# "Minimal_outflow":0.05, ## minimal outflow modulus of reservoir in mm/day, actual flow will be calculated by multiplying it with watershed area
 "Drying_days":0,	## days to change volume from PVOL to "Dry_fraction"*PVOL
 "Dry_fraction":0.33, ##  fraction of principal volume  (PVOL) to which reservoir is allowed to drain in "Drying_days" time
 "Active_depth":0.7	## depth (m) to which nutrients can mix in the reservoirs/lakes, if set to  big number (e.g. 100m , no reduction of reservoir volumes takes place)
}	
reservoirReleasetime = 2.0 ## time in days to release reservoirs from max to normal level
lakeParams = {
 "Default_depth":2.0,   ## default depth of reservoirs (used for volume calculations if volumes are not given)
 "Default_waterlevel_range":0.2,  ## default difference between highest and normal waterlevel (used for highest volume calculations if not given)
}
reservoirsEnabled = True

## parameters for annual average precipitation correction
# raster containing annual precipitation values
AnnualPrecipitationRaster = commonDataDir+"Rasters\\Precip.TIF"
# table containing annual precipitation values for observation stations
AnnualPrecipitationStationtable = ("obs","statpcp")
## fieldnames for station ID (ot should correspond to station IDs of WEATHER_DATA)
## and for precipitation
AnnualPFieldNames = {
 "StationID":"id",
 "Precipitation":"precip"
}
## table where catchment precipitation will be stored
catchmentPrecipitationtable = ("hru","precip_by_catch")
#objectid,catchmentid,count,area,mean
#########################################################################################
# WETLAND DATA
#########################################################################################
WetlandsVars = {
"wet_normD" : 2.0,	## average normal depth of water in wetland (m)
"wet_maxD" :3.0,	## average maximal depth of water in wetland (m)
"WetlandLandUseIDs":["WETL", "WETF"]	## list of landuses that define wetland (comma separated, each included in apostrophes!)
}


## regionalization by hydrological regions
## polygonal feature class representing hydrological regionsclc00_lt
regionFC = ("regionalization","hydro_regions")
fieldname_RegionCode = "Code" # fieldname representing hydrological region for catchment in regionFC
fieldname_RegionCodeWsh = "wshCode" # fieldname representing hydrological region for watershed
## table to store connection between model catchments and hydrological regions
tableCatchmentRegion = ("hru","catchments_regions")
## table to store watershed relation to regions, if empty then automatic assignment by the largest area will be used
## this is used by regionalization.prepareCatchmentRegions function to override automatic watershed reion codes (wshCode)
## this has no imact on catchment level region codes (Code)
tableWatershedRegion = ("regionalization","watershed_regions")

regionalization_override = commonDataDir+r"Regionalization\regionalization_override.txt"
## regional coefficient table must be MSAccess table
## must contain fields
##type = (V - value R- relative)
##table = SWAT table name
## coefficient == SWAT coefficient name
## columns with headers corresponding to fieldname_RegionCode
#REGIONALCOEFFICIENT_TABLE = ('regionalization','regional_coeff')
REGIONALCOEFFICIENT_TABLE = (commonDataDir+r'Coefficients.xlsx', 'RegionalCoefficients')
## catchmentGroups table defines groups of catchments by iD and it contains fields:
##catchmentGroupID - catchment group identifier
## catchmentID - catchment id
## catchment_coefficients table  defines catchment group specific coefficient values
## must contain fields
## catchmentGroupID - catchment group identifier
##type = (V - value R- relative)
##table = SWAT table name
## coefficient == SWAT coefficient name
## value - value of coefficient
#CATCHMENTCOEFFICIENT_TABLE = {"ValueTable":('regionalization','catchment_coeff'),"GroupTable":('regionalization','catchmentGroups') }
CATCHMENTCOEFFICIENT_TABLE = {"ValueTable":(commonDataDir+r'Coefficients.xlsx','CatchmentCoefficients'),
							 "GroupTable":(commonDataDir+r'Coefficients.xlsx','CatchmentGroups') }
###################################################################
## POINTSOURCE DATA
###################################################################
# pointsource monthly data in PAICSWAT format
# this file should contain unique integer pointsource ID as the first column
PS_MONTHLY_FILE = commonDataDir+"Pointsources/monthly.txt"
## table storing catchment ID for each of the pointsources
PS_catchment_table = ("point_sources","ps_catchment") # output
Field_PS_ID = "PSID"
Field_PS_Name = "PSName"
## small pointsource data (yearly)
## variable PS_YEARLY provides file name of yearly pointsource data of those pointsources that are not included in PS_MONTHLY_FILE
## it must be in MsAccess format
#PS_YEARLY = {"DB":setupDataDir+"PointSources/Small_PointSources.mdb", "Table":"Small_Points"}
# PS_YEARLY = ("point_sources", "small")
PS_YEARLY = ("point_sources", "small_up2023")

## field names of PS_YEARLY
PS_YEARLY_FIELDS= {
 "FN_ID":"id",                  # field name of field(integer) containing unique id 
 "FN_YEAR":"year",              # field name of field(integer) containing year 
 "FN_NAME":"name",              # field name of field(text) containing full name of point source 
 "FN_TYPE":"type",              # field name of field(integer) containing type of WWTP
 "FN_SUBSTANCE":"nutrient",     # field name of field(text) containing name of substance 
 "FN_VALUE":"concentration",    # field name of field(double) containing value of subtance concentration (in mg/l) 
 "FN_FLOW":"discharge",         # field name of field(double) containing value of flow of pointsource (in 1000 m^3/year)
 "FN_X":"x",	                # field name of field(double) containing value of pointsource X coordinate
 "FN_Y":"y" 	                # field name of field(double) containing value of pointsource Y coordinate
}
## table containing catchmentID for each of the PS_YEARLY rows
PS_YEARLY_CATCHMENT_TABLE = ("point_sources", "small_catch") # output
# this file should contain attached chatchment id
PS_ATTACHMENT_MANUAL = commonDataDir+r"Pointsources\pointsources_attachment_manual.txt"

## WATER USAGE DATA
#: water usage data file in PAICSWAT format
#: WUS_FILE should contain column named WaterUse where water usage in m^3/day is stored
#: ID column of WUS_FILE stored the same point source identifiers as in PS_MONTHLY_FILE
WUS_FILE = commonDataDir+"Pointsources/WaterUseMonthly.txt"

###
#landuse update variables
## by following two polygon classes landscape updates are defined
class LanduseUpdate:
	## following table and fields define relations between landscape update polygons and general
	## landuse groups as defined by PLANTLUCLASSES_TABLE field LUClass
	classes_1 = ("lup","clc00_lt")
	classes_2 = ("lup","clc06_lt")
	lookup_table = ("lup","luplookup")
	lu_1_field="CODE_00" ## landuse code field in LanduseUpdate.classes_1, this must be TEXT field
	lu_2_field="CODE_06" ## landuse code field in LanduseUpdate.classes_2, this must be TEXT field
	lookupfield="CODE_00" ## landuse code field in LanduseUpdate.lookup_table, this must be TEXT field
	groupfield="GROUPCODE" ## landuse group code in LanduseUpdate.lookup_table, this must be TEXT field
	## following two polygon classes will contain intersection of LanduseUpdate.classes_1 and LanduseUpdate.classes_2 with catchments
	catchments_1 = ("lup","corine2000")
	catchments_2 = ("lup","corine2006")
	## tables to store amounts of landuse group per catchment
	table_1 = ("lup","lup_table1")
	table_2 = ("lup","lup_table2")
	## table where landuse update proportional fractions per catchment is stored
	update_fractions = ("lup","lupupdate")
	## start date of landscape update (yyyy,mm,dd), if empty tuple =() - landuse update is switched off
	date = ()
	# name of scenario
	scenario_name = 'lup'



