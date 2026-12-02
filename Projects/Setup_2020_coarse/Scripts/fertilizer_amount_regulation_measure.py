import numpy_fix
import sys, os
os.add_dll_directory(r'F:\WPy64-3860\python-3.8.6.amd64\Library\bin')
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
# watershednamelist = ['BalticSea/AkmenaDane','BalticSea/Sventoji','BalticSea/Block1','BalticSea/KlaipedaChannel','BalticSea/Smeltale',
#                     'Bartuva/Apse','Bartuva/Bartuva','Dauguva/Birveta','Dauguva/Dysna','Dauguva/Druksa','Dauguva/Laukesa','Dauguva/Rauda',
 #                    'Dauguva/Stelmuze','Dubysa/Dubysa','Jura/Ezeruona','Jura/Jura','Jura/Sesuvis','LielupeMI/Block1','LielupeMI/Block2',
  #                   'LielupeMI/Block3','LielupeMI/Svete','Merkys/Merkys','Merkys/Merkys_upstr','Merkys/Pelesa','Merkys/Salcia','Merkys/Varene',
   #                  'Merkys/Verseka','Minija/Minija_dwnstr','Minija/Minija_midstr','Minija/Minija_upstr','Minija/Veivirzas','Minija/Zvelsa',
    #                 'Musa/Daugyvene','Musa/Kruoja','Musa/Kulpe','Musa/Levuo_dwnstr','Musa/Levuo_upstr','Musa/Mazupe','Musa/Musa_dwnstr',
     #                'Musa/Musa_Upstr','Musa/Pyvesa','Musa/Tatula','Nemunas/Atmata','Nemunas/BaltojiAncia','Nemunas/Gauja','Nemunas/Gege',
      #               'Nemunas/Jiesia','Nemunas/JuodojiAncia','Nemunas/Mituva','Nemunas/Nemunas_dwnstr','Nemunas/Nemunas_midstr','Nemunas/Nemunas_upstr',
       #              'Nemunas/Pakalne','Nemunas/Perseke','Nemunas/Sysa','Nemunas/Skirvyte','Nemunas/Streva','Nemunas/Verkne','Nemunelis/Apascia',
        #             'Nemunelis/Nemunelis_dwnstr','Nemunelis/Nemunelis_upstr','Neris/Lomena','Neris/Muse','Neris/Neris_dwnstr','Neris/Neris_upstr',
         #            'Neris/Vilnia','Neris/Voke','Nevezis/Aluona','Nevezis/Barupe','Nevezis/Kirsinas','Nevezis/Nevezis_dwnstr','Nevezis/Nevezis_midstr',
          #           'Nevezis/Nevezis_upstr','Nevezis/Obelis','Nevezis/Smilga','Nevezis/Susve','Prieglius/Prieglius','Sesupe/Jotija','Sesupe/Nova',
           #          'Sesupe/Pilve','Sesupe/Sesupe_dwnstr','Sesupe/Sesupe_upstr','Sesupe/Sirvinta','Sesupe/Visakis','Shventoji/Jara','Shventoji/Shventoji_A',
            #         'Shventoji/Shventoji_dwnstr','Shventoji/Shventoji_midstr','Shventoji/Siesartis','Shventoji/Sirvinta','Shventoji/Virinta','Shventoji/Vyzuona',
             #        'Venta/Block1','Venta/Dabikine','Venta/Uogys','Venta/Vadakstis','Venta/Varduva','Venta/Venta_dwnstr','Venta/Venta_upstr','Venta/Virvycia',
              #       'Zeimena/Dubinga','Zeimena/Kiauna','Zeimena/Lakaja','Zeimena/Zeimena','Zeimena/Zeimena_upstr']
watershednamelist = ['Nevezis/Aluona','Nevezis/Barupe','Nevezis/Kirsinas','Nevezis/Nevezis_dwnstr','Nevezis/Nevezis_midstr',
                     'Nevezis/Nevezis_upstr','Nevezis/Obelis','Nevezis/Smilga','Nevezis/Susve']
#watershednamelist = []
# watershednamelist = ['BalticSea/CuronianLagooon']
# watershednamelist = ['Nemunas/Nemunas_upstr']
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


settings.defaultCaseSubDir = "Fert_P_k_0.13"  ## name of SWAT setup subdirectory
# settings.defaultCaseSubDir = "default" ## name of SWAT setup subdirectory
scenarios = measures.Measures(project)

##=====================================================================
##  1.4.1.5.	Adapting amounts of chemical or/and organic fertilizers
##  on a regional or crop basis by setting percentage of fertilization
##  alteration or maximum amounts allowed for fertilization.
scenarios.implementMeasure(
    measures.measure_change_fertilization,
    watershednamelist=watershednamelist,
    application_fraction=1.0,
    fractiontype=measureFunctions.HruFractionType.first,
    landuse_list=[],
    soillist=[],
    fertilizersettings=measureFunctions.FertilizerModificationSettings(
        fertCoef=None,
        fertCoefN=2.29,
        fertCoefP=0.13,
        manureCoef=1.0,
        fertMaxN=None,
        fertMaxP=None,
        fertMaxManure=None,
        applicationType=measureFunctions.FertilizerApplicationTypes.default,
    ),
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
thread.start()