import sys, os
import pickle
import settings
import sqliteSetup
import catchments
import GISoperations
import config_utilities

# import calibration, regionalization


if config_utilities.options.config != None and os.path.exists(
    config_utilities.options.config
):
    print("Merging settings from file:", config_utilities.options.config)
    config_utilities.merge_settings(config_utilities.options.config)

## calibrated setup specific settings--------------------------------------------------------
## if this block is commented out then defalt setups (defore calibration) will be generated
import calibrated_settings

# settings.defaultCaseSubDir = "test" ## name of SWAT setup subdirectory
# calibrated_settings.setYearlyOutput()
##------------END of setup specific settings--------------------------------------------------

print("Project directory:", settings.projectDir)
print("======================LIST OF VARIABLES IN SETTINGS.PY======================")
config_utilities.print_settings_variables()  ## this line prints all variables from settings.py
print("============================================================================")
####################################################################################
## GIS part of script is very time-consuming, therefore commented-out              #
## GIS part prepares geospatial information needed for SWAT setup generation       #
####################################################################################
# GISoperations.GISOps(GISoperations.GISOpsList_All)

####################################################################################
## END of GIS part of script is time-consuming, therefore commented-out            #
############################################


settings.DebugingOptions.debug = False  # True
mayReadFromPickle = False  # True #False#
writeProjectToPickle = False  # True
projectPickleFile = settings.projectDir + "project_baseline_1.0_coarse.p"
###########################################################################################
## This part reads all information about setups in memory                                  #
############################################################################################
project = catchments.TProject.readProject(
    mayReadFromPickle, projectPickleFile, watershednamelist=[]
)
############################################
## watershednamelist
## this list could contain comma separated list of watersheds: eg. 
## watershednamelist = ['BalticSea/AkmenaDane','BalticSea/Sventoji','Nemunas/Sysa','Nemunas/Gege']
## if list is empty the regenerate all watersheds
watershednamelist = ["Venta/Uogys"]
# selection of watersheds for inlets
# list of watersheds for calculation
# [(Project name, True=for fine setup, False=for coarse setup, caseSubDir),...]
# By default all watersheds are coarse and case subdirectory cls
# is taken from variable defaultCaseSubDir
# Only setups that should be in fine resolution and/or in different caseSubDir should be listed
WatershedSelection = []  # [ ('Venta/Uogys',True, settings.defaultCaseSubDir)]
# #Example:
# WatershedSelection = [
# ("BalticSea/AkmenaDane", True, settings.defaultCaseSubDir),  # watershed in fine resolution, calculation to defaultCaseSubDir
# ("Bartuva/Bartuva", False, 'veryImportantCase'),    # watershed in coarse resolution, calculation to subdir named veryImportantCase
# ]
# #

import measures
import measureFunctions
import settings_measures

settings.defaultCaseSubDir = "basecase_test_012"  ## name of SWAT setup subdirectory
# settings.defaultCaseSubDir = "default" ## name of SWAT setup subdirectory
scenarios = measures.Measures(project)



##=====================================================================
##   1.4.1.1.	Introduction of new point sources or updating values
##   (flow, nutrient, sediment, BOD ) of existing once
scenarios.implement_aditional_point_sources(
    monthly_catchment_table = ("point_sources","ps_month_catchment"),
    yearly_catchment_table=("point_sources", "ps_year_catchment"),
    yearly_data_table=("point_sources", "ps_year_data"),
    ADPS_MONTHLY_FILE="G:/LIFE_AAA/swat_lt/Data/Pointsources/monthly_new.txt",
    COMB_MONTHLY_FILE=settings.commonDataDir + "PointSources/comb_monthly_measures.txt",
    ADPS_YEARLY_FILE="G:/LIFE_AAA/swat_lt/Data/Pointsources/Small_PointSources_test.txt",
)





if writeProjectToPickle:
    # if not (mayReadFromPickle and os.path.exists(projectPickleFile)):
    print("Writing project pickle...")
    pickle.dump(project, open(projectPickleFile, "wb"), -1)


############################################################################################
## Here starts main for loop over the watersheds that fills file and creates SWATPlus setup#
############################################################################################
sqliteSetup.fill_and_write_SWAT_Plus_setups(
    project, watershednamelist=watershednamelist, actionlist=[]
)
import calculation

thread = calculation.calculationLoop(
    project,
    watershednamelist=watershednamelist,
    watershedSelection=WatershedSelection,
    calcdependencies=False,
    ThreadCount=4,
)
# thread.start()
