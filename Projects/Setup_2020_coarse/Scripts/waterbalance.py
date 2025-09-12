import sys
sys.path.append('i:\Grupas\AAA\Lietuva2020\SWAT_Plus\Projects\Setup_2020_coarse\Scripts')
import settings
import result_processing
import catchments
import config


import case_select
wb_TXTFILE =settings.PAICSWAT_ROOT+'\\'+ f'test_wb_{settings.defaultCaseSubDir}.txt'
mayReadFromPickle = True
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])

watershednamelist = []
#watershednamelist = ['LielupeMI/Block2']
#watershednamelist = ["Bartuva/Bartuva"]
subwb = result_processing.prepare_sub_waterbalance(project,
watershednamelist = watershednamelist)
if wb_TXTFILE != "":
    print("Preparing water balance in:" + wb_TXTFILE)
    subwb.to_csv(wb_TXTFILE, sep='\t')
