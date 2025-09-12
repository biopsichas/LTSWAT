import os
import settings
import mdbSetup
def initializeSetups(project, createNew = True, watershednamelist = []):
	"""
    subroutine for preparation of watershed directory hierarchy
    and creating of [empty] *.mdb setup files for each of the watersheds
	watershednamelist -list of watersheds (in basinname/watershedname format) to process , if [] then all
    if createNew is true the existing mdb files will be overwritten
	"""
## check and create watersheds' root directory
	if not os.path.exists(settings.setupsDir):
		print("Creating directory of watersheds:"+settings.setupsDir)
		os.makedirs(settings.setupsDir)
	print("Root directory of watersheds:"+settings.setupsDir)
	
## iterate through watersheds and prepare directory structure and mdb files
	for wID, wshed in project.watersheds.items():
		if watershednamelist == [] or wshed.ProjectName() in watershednamelist:
			ms = mdbSetup.TmdbSetup(wshed)
			ms.CreateSetupPath()
			if not os.path.isfile(ms.mdbFilePath()) or createNew:
				print("Creating watershed:"+wshed.ProjectName())
				#ms.CreatemdbFile()
				#ms.createMDBWatershed()
				ms.CopymdbFileFromTemplate()
				ms.FillFeatureClasses()
#			ms.FillTablesDefault()


