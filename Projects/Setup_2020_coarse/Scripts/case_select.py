import sys, os
import settings
import config


# caseName="dec_tbl"
# #config.SetSelectedSWATVersion(config.SelectedSWATVersion)
# settings.defaultCaseSubDir=f"v_{caseName}_PAIC{config.SelectedSWATVersion.PAIC}"
# settings.DebugingOptions.debug = False
# #settings.PGDBhost = settings.DebugingOptions.PGDBhost_h_internal
# settings.DebugingOptions.debug = False
settings.projectPickleFile = settings.projectDir+f'project_1_0_coarse_{settings.defaultCaseSubDir}.p'

print("============================================")
print("============================================")
print(f"SWATVersion : {config.SelectedSWATVersion}")
print(f"defaultCaseSubDir : {settings.defaultCaseSubDir}")
print(f"projectPickleFile : {settings.projectPickleFile}")
print("============================================")
print("============================================")