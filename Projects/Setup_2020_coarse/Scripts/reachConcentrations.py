import sys
import settings
import result_processing
import catchments
import config

import case_select
mayReadFromPickle = True
output_TXTFILE =settings.PAICSWAT_ROOT+'\\reachconc_'+ f'{settings.defaultCaseSubDir}.txt'
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])

watershednamelist = []
#watershednamelist = ['LielupeMI/Block2']
#watershednamelist = ["Bartuva/Bartuva"]
#watershednamelist = ["Prieglius/Prieglius"]
results = result_processing.prepare_reach_concentrations(project,
watershednamelist = watershednamelist)
if output_TXTFILE != "":
    print("Preparing average river results in:" + output_TXTFILE)
    results.to_csv(output_TXTFILE, sep='\t')