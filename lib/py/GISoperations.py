# -*- coding: utf-8 -*-
"""
Created on Fri May 16 15:27:02 2014
All GIS operations for SWAT setup preparation
@author: Juris
"""
import settings
import catchments
import riverdata,atmosphericdeposition,bufferstrips,management,lakesReservoirs,precipCorrection
import HRUrasterOps
import regionalization,lup
import pointsources
import PG_helper

from enum import Enum, unique
@unique
class GISOps(Enum):
	CATCHMENT_CENTROIDS_AREAS="CATCHMENT_CENTROIDS_AREAS"
	SEGMENT_FIRST_LAST_POINTS="SEGMENT_FIRST_LAST_POINTS"
	#PREPARE_CATCHMENTS_BY_WATERSHED="PREPARE_CATCHMENTS_BY_WATERSHED"
	SEGMENT_LENGTHS="SEGMENT_LENGTHS"
	SLOPE_RASTER="SLOPE_RASTER"
	SLOPE_CLASSES="SLOPE_CLASSES"
	LANDUSE_RASTER="LANDUSE_RASTER"
	LUGROUPS_RASTER="LUGROUPS_RASTER"
	SOIL_RASTER="SOIL_RASTER"
	CATCHMENTID_RASTER="CATCHMENTID_RASTER"
	LUP="LUP"
	GLOBAL_HRU="GLOBAL_HRU"
	DRAINAGE_RASTER="DRAINAGE_RASTER"
	HRU_DRAINAGE="HRU_DRAINAGE"
	ATMOSPHERIC_DEPOSITION="ATMOSPHERIC_DEPOSITION"
	BUFFER_STRIPS="BUFFER_STRIPS"
	COUNTIES_RASTER="COUNTIES_RASTER"
	COUNTIES="COUNTIES"
	LARGEFARMS="LARGEFARMS"
	LARGEFARMS_RASTER="LARGEFARMS_RASTER"
	FERTILIZATON_REGIONS="FERTILIZATON_REGIONS"
	ELEVATION_AT_NODES="ELEVATION_AT_NODES"
	LAKES_BY_CATCHMENT="LAKES_BY_CATCHMENT"
	PRECIPITATION_CORRECTION="PRECIPITATION_CORRECTION"
	RIVER_WIDTH_DEPTH="RIVER_WIDTH_DEPTH"
	CATCHMENT_REGIONS="CATCHMENT_REGIONS"
	POINT_SOURCES="POINT_SOURCES"

GISOpsList_All=[op for op in GISOps]
GISOpsList_None=[]

def copyDataItem2PG( fn, tableName ):
	print(f"Copy data from {fn} to {tableName}")
	PG_helper.copyData2Database(tableName[0],tableName[1],fn[0],source_layer=fn[1], geometryType=None)

def LoadManagementData():
	def copyItem( fileFieldName, tableName ):
		fn = getattr(settings.ManagementTables,fileFieldName,None)
		if fn is not None:
			print(f"Copy data from {fn} to {tableName}")
			PG_helper.copyData2Database(tableName[0],tableName[1],fn[0],source_layer=fn[1], geometryType=None)
	copyItem("DataFilePlant", settings.ManagementTables.PLANT_TABLE)
	copyItem("DataFileUrban", settings.ManagementTables.URBAN_TABLE)
	copyItem("DataFileCn", settings.ManagementTables.CN_TABLE)
	copyItem("DataFilePlantMTG", settings.ManagementTables.PLANTMGT)
	copyItem("DataFileLUPROPS", settings.ManagementTables.LANDUSEPROPS)
	copyItem("DataFile_LIVESTOCK", settings.ManagementTables.LIVESTOCK)
	copyItem("DataFile_PLANTFERT", settings.ManagementTables.PLANTFERT)
	copyItem("DataFile_PLANTLUCLASSES", settings.ManagementTables.PLANTLUCLASSES)
	copyItem("DataFile_PLANNEDYIELD", settings.ManagementTables.PLANNEDYIELD)


def LoadForestData():
	fn = getattr(settings,"DataFile_FORESTBIOMASS",None)
	if fn is not None:
		copyDataItem2PG(fn, settings.FORESTBIOMASS_TABLE)

	
def LoadCatcmentData():
	cd = getattr(settings,"CatchmentData",None)
	if cd is not None:
		copyDataItem2PG(cd.DataFileCment, settings.CatchmentFile)
		copyDataItem2PG(cd.DataFileSeg, settings.RiverSegmentFile)
		copyDataItem2PG(cd.DataFileOut, settings.OutletTableFile)
		copyDataItem2PG(cd.DataFileTransf, settings.WaterTransferTable)
		copyDataItem2PG(cd.DataFileCmetWshed, settings.CatchmentsByWatershedTableFile)
		copyDataItem2PG(cd.DataFileWshed, settings.WatershedTableFile)

	
def GISOpss(operations:list=[]):
	def itemInList(op):
		#return (op in operations)or(op.value in operations)
		if isinstance(op, str):
			return op in [i.value.upper() for i in operations]
		else:
			return op in operations
	## preparing catchment centroids, areas ans segment lengths
	if itemInList(GISOps.CATCHMENT_CENTROIDS_AREAS):
		catchments.CalculateCatchmentCentroidsAndArea()
	if itemInList(GISOps.SEGMENT_FIRST_LAST_POINTS):
		catchments.AddSegmentFirstLastPoints()
	#if itemInList(GISOps.PREPARE_CATCHMENTS_BY_WATERSHED):
	#	catchments.PrepareFineCatchmentsByWatershed()
	if itemInList(GISOps.SEGMENT_LENGTHS):
		catchments.CalculateSegmentLength()
#	## calculate slope
	if itemInList(GISOps.SLOPE_RASTER):
		HRUrasterOps.calculateSlopeRaster(settings.DEMFile,settings.SlopeFile)
#	## delineating HRUs
	if itemInList(GISOps.SLOPE_CLASSES):
		HRUrasterOps.prepareHRUs(["SlopeClasses"])
	if itemInList(GISOps.LANDUSE_RASTER):
		HRUrasterOps.prepareHRUs(["Landuse"])
	if itemInList(GISOps.LUGROUPS_RASTER):
		HRUrasterOps.prepareHRUs(["LUGROUPS"])
	if itemInList(GISOps.SOIL_RASTER):
		HRUrasterOps.prepareHRUs(["Soil"])
	if itemInList(GISOps.CATCHMENTID_RASTER):
		HRUrasterOps.prepareHRUs(["CatchmentID"])
	if itemInList(GISOps.GLOBAL_HRU):
		HRUrasterOps.prepareHRUs(["GlobalHRUs"])
	##HRUrasterOps.prepareHRUs(["FILTEREDHRUS"])## this is not required and is here just for information
	## preparing HRU dependent rasters
	if itemInList(GISOps.DRAINAGE_RASTER):
		HRUrasterOps.prepareHRUs(['DRAINAGE_RASTER'])
	if itemInList(GISOps.HRU_DRAINAGE):
		HRUrasterOps.prepareHRUs(['HRU_DRAINAGE'])
	if itemInList(GISOps.ATMOSPHERIC_DEPOSITION):
		atmosphericdeposition.prepareAtmosphericDepositionLayers()
	if itemInList(GISOps.BUFFER_STRIPS):
		bufferstrips.prepareBufferStripLayers()
	if itemInList(GISOps.COUNTIES_RASTER):
		management.prepareCountiesraster()
	if itemInList(GISOps.COUNTIES):
		management.prepareCountiesByHRUs()
		management.landuseGroupsByCounties()
	if itemInList(GISOps.LARGEFARMS_RASTER):
		if hasattr(settings.LargeFarms,'Active') and settings.LargeFarms.Active:
			management.prepareLargeFarms_Raster()
		else:
			print("SKIP LARGE FARMS RASTER CREATION")
	if itemInList(GISOps.LARGEFARMS):
		if hasattr(settings.LargeFarms,'Active') and settings.LargeFarms.Active:
			management.prepareLargeFarms()
		else:
			print("SKIP LARGE FARMS CREATION")
	if itemInList(GISOps.FERTILIZATON_REGIONS):
		management.prepareCatchmentsByFertregions()
	if itemInList(GISOps.ELEVATION_AT_NODES):
		riverdata.ElevationAtNodes()
	if itemInList(GISOps.LAKES_BY_CATCHMENT):
		lakesReservoirs.prepareLakesByCatchments()
	if itemInList(GISOps.PRECIPITATION_CORRECTION):
		precipCorrection.calcCatchmentPrecipitation()
	if itemInList(GISOps.RIVER_WIDTH_DEPTH):
		riverdata.PrepareRiverData()
	if itemInList(GISOps.CATCHMENT_REGIONS):
		regionalization.prepareCatchmentRegions()
	if itemInList(GISOps.LUP):
		lup.prepareLUPbyCatchments()
	if itemInList(GISOps.POINT_SOURCES):
		pointsources.pointSourcesbyCatchments()
		pointsources.yearlypointSourcesbyCatchments()
	## preparing txt files from tables
	#if itemInList(GISOps.GLOBAL_HRU):
	#	HRUrasterOps.attributes_tofile(settings.globalHRUraster,settings.globalHRUtxt)
	#	HRUrasterOps.attributes_tofile(settings.HRUslopeTable,settings.HRUslopetxt)
	#if itemInList(GISOps.DRAINAGE_RASTER):
	#	HRUrasterOps.attributes_tofile(settings.Drainage.HRUDRAINAGE_TABLE,settings.Drainage.HRUDRAINAGE_TABLEtxt)
	#if itemInList(GISOps.COUNTIES):
	#	HRUrasterOps.attributes_tofile(settings.Counties.HRUraster,settings.countiesHRUtxt)
	#	HRUrasterOps.attributes_tofile(settings.lugroupbycountyraster,settings.lugroupbycountyrasterTxt) 
	#if itemInList(GISOps.ELEVATION_AT_NODES):
	#	HRUrasterOps.attributes_tofile(settings.nodeElevationFile,settings.nodeElevationTxtFile)
	#if itemInList(GISOps.LARGEFARMS):
	#	HRUrasterOps.attributes_tofile(settings.hrulargefarms,settings.hrulargefarms_txt)
