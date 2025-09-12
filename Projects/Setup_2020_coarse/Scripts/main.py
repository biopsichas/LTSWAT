import sys, os
import pickle
import settings
import sqliteSetup
import catchments
import GISoperations
import config
import config_utilities
#import calibration, regionalization

#config.SetSelectedSWATVersion(config.SelectedSWATVersion)
print(f'Calculating by {config.SWAT_EXE}')

# lib/config.py SWAT_EXE

if config_utilities.options.config != None and os.path.exists(config_utilities.options.config):
	print("Merging settings from file:", config_utilities.options.config)
	config_utilities.merge_settings(config_utilities.options.config)

## calibrated setup specific settings--------------------------------------------------------
## if this block is commented out then defalt setups (defore calibration) will be generated
import calibrated_settings

#settings.defaultCaseSubDir = "test" ## name of SWAT setup subdirectory
#calibrated_settings.setYearlyOutput()
##------------END of setup specific settings--------------------------------------------------

print("Project directory:", settings.projectDir)
print("======================LIST OF VARIABLES IN SETTINGS.PY======================")
config_utilities.print_settings_variables() ## this line prints all variables from settings.py
print("============================================================================")
####################################################################################
## GIS part of script is very time-consuming, therefore commented-out              #
## GIS part prepares geospatial information needed for SWAT setup generation       #
# GOps=GISoperations.GISOps
# GISoperations.GISOpss([GOps.GLOBAL_HRU])
# GISoperations.GISOpss([GOps.HRU_DRAINAGE])
####################################################################################
#GISoperations.GISoperations(GISoperations.GISOpsList_All)
####################################################################################
## END of GIS part of script is time-consuming, therefore commented-out            #
####################################################################################

#settings.DebugingOptions.debug = False
import case_select
mayReadFromPickle = False #False#
writeProjectToPickle = True#True False
projectPickleFile = settings.projectPickleFile#projectDir+f'project_1_0_coarse_{settings.defaultCaseSubDir}.p'
###########################################################################################
## This part reads all information about setups in memory                                  #
############################################################################################
# if we are sure that project data in the database have not changed we can read all project from pickle it speeds up reading
project=catchments.TProject.readProject(mayReadFromPickle, projectPickleFile, watershednamelist=[])


#settings.mineralFertilizertable = settings.projectDir+"GIS/hru.gdb/fertilizer_SWAT"
#project.mgtproj.CalculateFertilizerPerHRU() ## fertilizer raster is not directly used by next steps, but this could be uncomented to produce fertilization rasters
#sys.exit()
#project.mgtproj.county_livestock_density_to_table()
## measurement data
#calibration.assign_measurement_stations()
#calibration.measurement_station_areas(project)
#checks.checkLanduseSWATtable(project)
#checks.checkSoilSWATtable(project)


if writeProjectToPickle:
	#if not (mayReadFromPickle and os.path.exists(projectPickleFile)):
	print('Writing project pickle...')
	pickle.dump(project, open(projectPickleFile, "wb"),-1)

############################################################################################
## Here starts main for loop over the watersheds that fills mdb file and creates SWAT setup#
############################################################################################
## this list could contain comma separated list of watersheds: eg. #watershednamelist = ['BalticSea/AkmenaDane','BalticSea/Sventoji','Nemunas/Sysa','Nemunas/Gege']
## if empty the regenerate all watersheds
watershednamelist = ['BalticSea/AkmenaDane']

# selection of watersheds for inlets
# list of watersheds for calculation
#[(Project name, True=for fine setup, False=for coarse setup, caseSubDir),...]
# By default all watersheds are coarse and case subdirectory cls
# is taken from variable defaultCaseSubDir
# Only setups that should be in fine resolution and/or in different caseSubDir should be listed
WatershedSelection = []#[ ('Venta/Uogys',True, settings.defaultCaseSubDir)]
# #Example:
# WatershedSelection = [
# ("BalticSea/AkmenaDane", True, settings.defaultCaseSubDir),  # watershed in fine resolution, calculation to defaultCaseSubDir
# ("Bartuva/Bartuva", False, 'veryImportantCase'),    # watershed in coarse resolution, calculation to subdir named veryImportantCase
# ]
# #
#watershednamelist = ['LielupeMI/Block3']
#watershednamelist = ['BalticSea/AkmenaDane']
#watershednamelist = ['Nevezis/Nevezis_upstr']
#watershednamelist = ['Dubysa/Dubysa']
#watershednamelist = ['Nevezis/Aluona']
#watershednamelist = ['Venta/Uogys']
#watershednamelist = ['BalticSea/CuronianLagooon']
#watershednamelist = ['Venta/Virvycia','Venta/Venta_dwnstr','Venta/Uogys', 'Venta/Dabikine','Venta/Venta_upstr','Venta/Vadakstis'] #['Nevezis\Nevezis_upstr
#watershednamelist = ['Venta/Venta_dwnstr']
#watershednamelist = ["Merkys/Merkys","Merkys/Merkys_upstr","Merkys/Pelesa","Merkys/Salcia","Merkys/Varene","Merkys/Verseka",
#"Sesupe/Jotija","Sesupe/Nova","Sesupe/Pilve","Sesupe/Sesupe_dwnstr","Sesupe/Sesupe_upstr","Sesupe/Sirvinta","Sesupe/Visakis",
#"Minija/Minija_dwnstr","Minija/Minija_midstr","Minija/Minija_upstr","Minija/Veivirzas","Minija/Zvelsa"]
#watershednamelist = ["Bartuva/Bartuva"]
#watershednamelist = ['Neris/Neris_upstr']
#watershednam#elist = ["Merkys/Merkys_upstr"]
#watershednamelist = ["Venta/Uogys"]
#watershednamelist = ["Dauguva/Stelmuze"]
#watershednamelist = ["Nevezis/Smilga"]
#watershednamelist = ["Nemunas/Nemunas_upstr"]
#watershednamelist = ["Neris/Neris_upstr"]
# watershednamelist = ["Venta/Block1","Venta/Dabikine"
# "Venta/Uogys",
# "Venta/Vadakstis",
# "Venta/Varduva",
# "Venta/Venta_dwnstr",
# "Venta/Venta_upstr",
# "Venta/Virvycia"]

#watershednamelist = ["Jura/Jura", "Musa/Kulpe"]

sqliteSetup.fill_and_write_SWAT_Plus_setups(project, watershednamelist = watershednamelist, actionlist = [])

import calculation
thread = calculation.calculationLoop(project, watershednamelist=watershednamelist,watershedSelection=WatershedSelection,
				calcdependencies = False, ThreadCount = 10)
thread.start()
