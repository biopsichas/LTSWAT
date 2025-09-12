# -*- coding: utf-8 -*-
"""
Created on Mon Feb 02 09:38:53 2015
This file contains modifications of settings.py variables for calibrated setup
@author: Juris
"""
import settings

#settings.defaultCaseSubDir = "results_v20150223" ## name of SWAT setup subdirectory
##settings.defaultCaseSubDir = "results_v20150120_yearly" ## name of SWAT setup subdirectory
#settings.REGIONALCOEFFICIENT_TABLE =('regionalization',"RegionalCoefficients_v201501") ## calibrated regional coefficient table
#settings.CATCHMENTCOEFFICIENT_TABLE["ValueTable"] =('regionalization',"catchment_coefficients_calibrated") ## calibrated catchment coefficient table
##settings.CROP_TABLE["Table"] = "crop_calibrated"
#settings.SWAT2012DB.CROP_TABLE = ("calibration","crop_v20150223")
#settings.SWAT2012DB.FERT_TABLE = ("calibration","fert_v201501")
##settings.PLANTMGT_TABLE["Table"] ="PlantMNG_v201501" ## modified plant management table
##settings.PLANTMGT_TABLE["Table"] ="PlantMNG_v20150205" ## modified plant management table
##settings.PLANTMGT_TABLE["Table"] ="PlantMNG_v20150223"
#settings.Fert.PLANTMGT=("fert","PlantMNG_v20150223")
#settings.Fert.PLANNEDYIELD=("fert","Yield_data_v201501") ## modified yield table
#settings.reservoirParams["Active_depth"] = 0.7   ## active mixing depth of reservoirs
#settings.PAICSWAT_INI=settings.setupsDir+"PAICSWAT_calibrated/paicswat.ini" ## paicswat_ini file location
##settings.PAICSWAT_INI=settings.setupsDir+"PAICSWAT_calibrated_LUP/paicswat.ini" ## paicswat_ini file location
##settings.lup_date = (2006,1,1)

#def setYearlyOutput():
## these are the settings for yearly output and HRU loads, necessary for apportionment
#	settings.SimulationPeriod["IPRINT"] = 2
#	settings.defaultCoefficients.append(("V", "CIO", "IPDHRU1", 0))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS1", 22))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS2", 51))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS3", 52))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS4", 53))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS5", 54))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS6", 55))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS7", 57))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS8", 58))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS9", 59))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS10", 66))
#	settings.defaultCoefficients.append(("V", "CIO", "IPDVAS11", 75))
