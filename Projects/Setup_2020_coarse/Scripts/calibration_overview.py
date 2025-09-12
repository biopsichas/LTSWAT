import sys
sys.path.append('i:\Grupas\AAA\Lietuva2020\SWAT_Plus\Projects\Setup_2020_coarse\Scripts')
import settings
import calibration
import catchments
import config


import case_select

statistics_TXTFILE =settings.PAICSWAT_ROOT+'\\test_calval_'+ f'{settings.defaultCaseSubDir}.txt'
settings.SimulationPeriod["NYSKIP"] = 3
#settings.SimulationPeriod["NBYR"] = 19 # up to 2012 (including)
#statistics_TXTFILE =settings.PAICSWAT_ROOT+'\\test_calval_1997_2012.txt'

#calibration_fraction=2.0/3.0
calibration_fraction=0.0
allow_normalize_by_area=False

mayReadFromPickle = True
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])

watershednamelist = []
#watershednamelist = ["BalticSea/AkmenaDane"]
#watershednamelist = ['LielupeMI/Block2']
#watershednamelist = ["Bartuva/Bartuva"]
stats = calibration.prepare_calibration_overview(project,
watershednamelist = watershednamelist,
txtFileName = statistics_TXTFILE,
calibration_fraction = calibration_fraction, allow_normalize_by_area = allow_normalize_by_area)