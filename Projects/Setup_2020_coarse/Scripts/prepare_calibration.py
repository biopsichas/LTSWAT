import settings
import calibration
import catchments
import config

import case_select
mayReadFromPickle = True
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])
calibration.assign_measurement_stations()
calibration.measurement_station_areas(project)