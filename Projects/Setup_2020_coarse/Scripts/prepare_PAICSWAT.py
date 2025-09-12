import settings
import calibration
import catchments
import config

import case_select
mayReadFromPickle = True

project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])
import initPAICSWAT
# prepare_calibration should be run before prepare_PAICSWAT if connection between measurement stations and watersheds are required in PAICSWAT
initPAICSWAT.prepare_PAICSWAT(project, PAICSWATDataDir=settings.PAICSWAT_ROOT + "/Data",
                              PAICSWAT_INI = settings.PAICSWAT_INI,
                              # set overwriteData=True if geometry for PAICSWAT needs to be regenerated
                              overwriteData = False )
initPAICSWAT.FillPaicSWAT_forsetups(project, watershednamelist = [])
