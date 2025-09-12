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
mayReadFromPickle = True  # True #False#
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

def test_my_measure(measures_to_test):
    settings.defaultCaseSubDir = "testmeasures" + "_" + measures_to_test[0] ## name of SWAT setup subdirectory
    # settings.defaultCaseSubDir = "default" ## name of SWAT setup subdirectory
    scenarios = measures.Measures(project)


    # measures_to_test = ["1.4.1.1.", "1.4.1.2", "1.4.1.3a", "1.4.1.3b", "1.4.1.4",
    # "1.4.1.5", "1.4.1.6", "1.4.1.7", "1.4.1.8a", "1.4.1.8b", "1.4.1.9", "1.4.1.10", "1.4.1.11"]
    # settings.defaultCaseSubDir = "testmeasures_14111"
    # measures_to_test = ["1.4.1.11"]
    ##=====================================================================
    ##   1.4.1.1.	Introduction of new point sources or updating values
    ##   (flow, nutrient, sediment, BOD ) of existing once
    if "1.4.1.1." in measures_to_test:
        try:
            scenarios.implement_aditional_point_sources(
                monthly_catchment_table = ("point_sources","ps_month_catchment"),
                yearly_catchment_table=("point_sources", "ps_year_catchment"),
                yearly_data_table=("point_sources", "ps_year_data"),
                ADPS_MONTHLY_FILE=settings.commonDataDir + "PointSources/monthly_measures.txt",
                COMB_MONTHLY_FILE=settings.commonDataDir + "PointSources/comb_monthly_measures.txt",
                ADPS_YEARLY_FILE=settings.commonDataDir + "PointSources/Small_PointSources_measures.txt",
            )
            print("All is good 1.4.1.1.")
        except:
            print("An error occurred 1.4.1.1.")

    ##=====================================================================
    ##  1.4.1.2.	Conversion of one type land uses with given ratio
    ##  setting to the other types on all country territory or only
    ##  specific regions.
    if "1.4.1.2" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_landuse_conversion_group,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                croplist=[],
                soillist=[],
                fractiontype=measureFunctions.HruFractionType.first,
                conversion=measureFunctions.LUConversionGroups(
                    settings.groupCodeForest, settings.groupCodeAgriculture
                ),
            )
            print("All is good 1.4.1.2")
        except:
            print("An error occurred 1.4.1.2")
    ## Alternavive of landuseConversionGroup than allowes to change specific
    ## landeuse code to another
    ##
    # scenarios.implementMeasure(
    #    measures.measure_landuse_conversion,
    #    watershednamelist=watershednamelist,
    #    application_fraction=1.0,
    #    fractiontype = measureFunctions.HruFractionType.first,
    #    conversion = measureFunctions.LUConversion('AGRC','BARL')
    # )


    ##=====================================================================
    ##  1.4.1.3.	Introduction of vegetative cover in autumn and winter
    ##  through catch crops.
    ##
    ##
    if "1.4.1.3a" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_catchcrops,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                fractiontype=measureFunctions.HruFractionType.first,
                landuse_list=[],
                soillist=[],
            )
            print("All is good 1.4.1.3a")
        except:
            print("An error occurred 1.4.1.3a")
    ##
    # scenarios.implementMeasure(
    #    measures.measure_plant_cover_in_winter,
    #    watershednamelist=watershednamelist,
    #    application_fraction=1.0,
    #    fractiontype = measureFunctions.HruFractionType.first,
    #    landuse_list=[],
    #    soillist=[]
    # )
    ##
    if "1.4.1.3b" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_planting_of_winter_crops,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                fractiontype=measureFunctions.HruFractionType.first,
                landuse_list=[],
                soillist=[],
            )
            print("All is good 1.4.1.3b")
        except:
            print("An error occurred 1.4.1.3b")

    ##=====================================================================
    ##  1.4.1.4.	Application of reduced or no tillage technology,
    ##  alteration of tillage timing.
    if "1.4.1.4" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_no_plough_technology,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                fractiontype=measureFunctions.HruFractionType.first,
                landuse_list=[],
                soillist=[],
            )
            print("All is good 1.4.1.4")
        except:
            print("An error occurred 1.4.1.4")

    # scenarios.implementMeasure(
    #    measures.measure_substituting_autumn_ploughing_with_spring_ploughing,
    #    watershednamelist=watershednamelist,
    #    application_fraction=1.0,
    #    fractiontype = measureFunctions.HruFractionType.first,
    #    landuse_list=[],
    #    soillist=[]
    # )

    # scenarios.implementMeasure(
    #    measures.measure_postponing_a_sod_ploughing_to_late_autumn,
    #    watershednamelist=watershednamelist,
    #    application_fraction=1.0,
    #    fractiontype = measureFunctions.HruFractionType.first,
    #    landuse_list=[],
    #    soillist=[]
    # )


    ##=====================================================================
    ##  1.4.1.5.	Adapting amounts of chemical or/and organic fertilizers
    ##  on a regional or crop basis by setting percentage of fertilization
    ##  alteration or maximum amounts allowed for fertilization.
    if "1.4.1.5" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_change_fertilization,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                fractiontype=measureFunctions.HruFractionType.first,
                landuse_list=[],
                soillist=[],
                fertilizersettings=measureFunctions.FertilizerModificationSettings(
                    fertCoef=None,
                    fertCoefN=1.0,
                    fertCoefP=1.0,
                    manureCoef=1.0,
                    fertMaxN=None,
                    fertMaxP=None,
                    fertMaxManure=None,
                    applicationType=measureFunctions.FertilizerApplicationTypes.default,
                ),
            )
            print("All is good 1.4.1.5")
        except:
            print("An error occurred 1.4.1.5")

    ##=====================================================================
    ##  1.4.1.6.	Adapting available timing for the applications of
    ##  chemical or/and organic fertilizers.
    if "1.4.1.6" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_fertilizertiming,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                fractiontype=measureFunctions.HruFractionType.first,
                landuse_list=[],
                soillist=[],
            )
            print("All is good 1.4.1.6")
        except:
            print("An error occurred 1.4.1.6")

    ##=====================================================================
    ##  1.4.1.7.	Application of advanced fertilization techniques
    ##  (like combi-drilling, incorporation of fertilizers) to decrease
    ##  nutrient leakage and to raise nutrient absorption efficiency.
    if "1.4.1.7" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_change_fertilization,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                landuse_list=[],
                soillist=[],
                fertilizersettings=measureFunctions.FertilizerModificationSettings(
                    fertCoef=1.0,
                    fertCoefN=None, fertCoefP=None, manureCoef=None,
                    fertMaxN=None,  fertMaxP=None,  fertMaxManure=None,
                    applicationType=measureFunctions.FertilizerApplicationTypes.drill,
                ),
            )
            print("All is good 1.4.1.7")
        except:
            print("An error occurred 1.4.1.7")

    ##=====================================================================
    ##  1.4.1.8.	Introduction or enlarging grassed waterways and buffer
    ##  zones along water and erosion sensitive areas.
    if "1.4.1.8a" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_grassedwaterways,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                landuse_list=[],
                soillist=[],
                fractiontype=measureFunctions.HruFractionType.first,
                grassedwaterway=measureFunctions.GrassedWaterWayForMeasures,
            )
            print("All is good 1.4.1.8a")
        except:
            print("An error occurred 1.4.1.8a")

    if "1.4.1.8b" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_filterstrips,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                landuse_list=[],
                soillist=[],
                fractiontype=measureFunctions.HruFractionType.first,
                filterstrip=measureFunctions.FilterStripForMeasures,
            )
            print("All is good 1.4.1.8b")
        except:
            print("An error occurred 1.4.1.8b")

    ##=====================================================================
    ##  1.4.1.9.	Introduction of managed drainage into fields
    ##  (if feasible within current SWAT version capabilities).
    if "1.4.1.9" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_tiledrain,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                landuse_list=[],
                soillist=[],
                fractiontype=measureFunctions.HruFractionType.first,
                tiledrain=measureFunctions.TileDrainForMeasures,
            )
            print("All is good 1.4.1.9")
        except:
            print("An error occurred 1.4.1.9")


    ##=====================================================================
    ##  1.4.1.10.	Introduction of sedimentation ponds and wetlands within
    ##  subbasin areas (not on the modeled river network and on the modeled
    ##  river network).
    if "1.4.1.10" in measures_to_test:
        try:
            scenarios.introduction_of_sedimentation_ponds_and_wetlands(
                watershednamelist=watershednamelist,
                landuse_to_wetland={
                    settings.groupCodeAgriculture: dict(hru_ps=0.0001, hru_es=0.0001),
                    settings.groupCodePasture: dict(hru_ps=0.0001, hru_es=0.0001),
                },
            )
            print("All is good 1.4.1.10")
        except:
            print("An error occurred 1.4.1.10")

    ##=====================================================================
    ##  1.4.1.11.	Application of pesticides on selected crops on all
    ##  country territory or only specific regions and for specific time periods.
    if "1.4.1.11" in measures_to_test:
        try:
            scenarios.implementMeasure(
                measures.measure_pesticides,
                watershednamelist=watershednamelist,
                application_fraction=1.0,
                landuse_list=[],
                soillist=[],
            )
            print("All is good 1.4.1.11")
        except:
            print("An error occurred 1.4.1.11")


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
    thread.start()
