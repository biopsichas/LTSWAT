import sys
import settings
import catchments
import config
import retention
import case_select

mayReadFromPickle = False
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])
watershednamelist = []
for year in range(2020, 2026):
    output_file_detailed =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_detailed_{settings.defaultCaseSubDir}_{year}.xlsx'
    output_file =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_{settings.defaultCaseSubDir}_{year}.xlsx'
    output, groupedOutput = retention.CalculateApportionment(project, watershednamelist,  startyear=year, endyear=year)
    output.OutputXls(output_file_detailed)
    groupedOutput.OutputXls(output_file)
