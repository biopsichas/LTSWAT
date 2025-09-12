# -*- coding: utf-8 -*-
"""
Created on Mon Feb 02 09:38:53 2015
This file contains modifications of settings.py variables for baseline setup
@author: Juris
"""
import settings
import measures
import measureFunctions
from typing import Set, Any, List, Dict, Iterable, Optional, Tuple, NamedTuple

settings.defaultCaseSubDir = "baseline" ## name of SWAT setup subdirectory

# additional plant table
settings.Measures_AdditionalPlants = ("measures", "additionalplants")
# light soil table
settings.Measures_LightSoils = ("measures", "lightsoilflags")


