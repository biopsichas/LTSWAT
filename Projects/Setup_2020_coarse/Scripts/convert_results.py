import sys, os
import numpy as np
import settings
import sqliteSetup
import catchments
import initPAICSWAT
import datetime
import convertOutputToPAICSWAT
import config

import case_select
mayReadFromPickle = True
writeProjectToPickle = False#True


###########################################################################################
## This part reads all information about setups in memory                                  #
############################################################################################
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])
watershednamelist = []#["Bartuva/Bartuva"]
#watershednamelist = ['LielupeMI/Block2']
initPAICSWAT.FillPaicSWAT_forsetups(project, watershednamelist)
# for wshid, wsh in project.watersheds.items():
#     if wsh.ProjectName() in watershednamelist or len(watershednamelist)==0:
#         print(wsh.ProjectName())
#         caseSubDir = settings.projectDir+f"Watersheds\\{wsh.ProjectName()}\\"+settings.defaultCaseSubDir
#         convertOutputToPAICSWAT.convertAll(caseSubDir,
#                                         startdate=datetime.datetime(
#                                         settings.SimulationPeriod["IYR"] + settings.SimulationPeriod["NYSKIP"],1, 1)
#                                         )
