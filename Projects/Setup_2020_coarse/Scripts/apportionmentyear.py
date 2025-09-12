import sys
import settings
import catchments
import config
import retentionyear

import case_select
#settings.PGDBhost = settings.DebugingOptions.PGDBhost

output_file =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_{settings.defaultCaseSubDir}.xlsx'
output_file_detailed =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_detailed_{settings.defaultCaseSubDir}.xlsx'

mayReadFromPickle = False
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])

watershednamelist = []

startyear, endyear = 2021, 2021

output, groupedOutput = retentionyear.CalculateApportionment(project, watershednamelist,  startyear=startyear, endyear=endyear, )

groupedOutput.OutputXls(output_file)
output.OutputXls(output_file_detailed)
