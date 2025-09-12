import sys, os
import pickle
import settings
import sqliteSetup
import catchments
import GISoperations
import config_utilities
#import calibration, regionalization


if config_utilities.options.config != None and os.path.exists(config_utilities.options.config):
	print("Merging settings from file:", config_utilities.options.config)
	config_utilities.merge_settings(config_utilities.options.config)

#PGDBhost = DebugingOptions.PGDBhost

print("Project directory:", settings.projectDir)
print("======================LIST OF VARIABLES IN SETTINGS.PY======================")
config_utilities.print_settings_variables() ## this line prints all variables from settings.py
print("============================================================================")
####################################################################################
## GIS part of script is very time-consuming, therefore commented-out              #
## GIS part prepares geospatial information needed for SWAT setup generation       #
####################################################################################

####################################################################################
## END of GIS part of script is time-consuming, therefore commented-out            #
####################################################################################
###  GISoperations.GISoperations(GISoperations.GISOpsList_All) # performe all GIS operations
GOps=GISoperations.GISOps
# #GISoperations.GISOpss([GOps.SLOPE_RASTER,GOps.SLOPE_CLASSES]) 
# GISoperations.GISOpss([GOps.LANDUSE_RASTER])
# #GISoperations.GISOpss([GOps.SOIL_RASTER])
# GISoperations.GISOpss([GOps.DRAINAGE_RASTER]) 
#GISoperations.GISOpss([GOps.LARGEFARMS_RASTER]) 
#GISoperations.GISOpss([GOps.COUNTIES_RASTER])
#GISoperations.GISOpss([GOps.CATCHMENT_CENTROIDS_AREAS, GOps.SEGMENT_LENGTHS])
#GISoperations.GISOpss([GOps.SEGMENT_FIRST_LAST_POINTS])
#GISoperations.GISOpss([GOps.CATCHMENTID_RASTER])
GISoperations.GISOpss([GOps.GLOBAL_HRU])
GISoperations.GISOpss([GOps.HRU_DRAINAGE])
#GISoperations.GISOpss([GOps.ATMOSPHERIC_DEPOSITION])
# GISoperations.GISOpss([GOps.BUFFER_STRIPS])
#GISoperations.GISOpss([GOps.LUGROUPS_RASTER])
#GISoperations.GISOpss([GOps.COUNTIES])
#GISoperations.GISOpss([GOps.LARGEFARMS])
# GISoperations.GISOpss([GOps.LUGROUPS_RASTER])
#GISoperations.GISOpss([GOps.FERTILIZATON_REGIONS])
#GISoperations.GISOpss([GOps.ELEVATION_AT_NODES])
#GISoperations.GISOpss([GOps.LAKES_BY_CATCHMENT])
#GISoperations.GISOpss([GOps.PRECIPITATION_CORRECTION])
#GISoperations.GISOpss([GOps.RIVER_WIDTH_DEPTH])
#GISoperations.GISOpss([GOps.CATCHMENT_REGIONS])
#GISoperations.GISOpss([GOps.LUP]) 
#GISoperations.GISOpss([GOps.POINT_SOURCES])
####################################################################################
## END of GIS part of script is time-consuming, therefore commented-out            #
####################################################################################