import sys, os
import settings
import config

caseName="new_landuse"
#caseName="NitrateDirReports_2016_2023"
#caseName="Fertilizer 5 perc"
#caseName="Base 2020_2022"
#caseName="Base_2017_2020"
#caseName="Fert_N_k_0.11"
#config.SetSelectedSWATVersion(config.SelectedSWATVersion)
settings.defaultCaseSubDir=f"{caseName}"
settings.DebugingOptions.debug = False
#settings.PGDBhost = settings.DebugingOptions.PGDBhost_h_internal
settings.DebugingOptions.debug = False
settings.projectPickleFile = settings.projectDir+f'project_1_0_coarse_{settings.defaultCaseSubDir}.p'

print("============================================")
print("============================================")
print(f"SWATVersion : {config.SelectedSWATVersion}")
print(f"defaultCaseSubDir : {settings.defaultCaseSubDir}")
print(f"projectPickleFile : {settings.projectPickleFile}")
print("============================================")
print("============================================")