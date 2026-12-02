import sys
import settings
import catchments
import config
import retention
mayReadFromPickle = False
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])
watershednamelist = []
for year in range(1994, 2020):
    output_file_detailed =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_detailed_{settings.defaultCaseSubDir}_{year}.xlsx'
    output, groupedOutput = retention.CalculateApportionment(project, watershednamelist,  startyear=year, endyear=year)
    output.OutputXls(output_file_detailed)
