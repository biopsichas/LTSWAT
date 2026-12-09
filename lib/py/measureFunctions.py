import settings
import management
from enum import Enum, unique
from typing import Set, Any, List, Dict, Iterable, Optional, Tuple, NamedTuple


class HRULevelMeasure():
	def __init__(self, testfunction, modifyfunction, name="", mgtid = None, plantnmg = None, luclass=None):
		self.testfunction=testfunction
		self.modifyfunction=modifyfunction
		self.name=name
		self.mgtid = mgtid
		self.plantnmg = plantnmg
		self.luclass = luclass

	def get(self, key, default=None):
		return getattr(self, key, default)

	def __getitem__(self, key):
		return getattr(self, key)


def islightsoil(hru, **p):
	return hru.soil.code.upper() in hru.catchment.watershed.project.lighsoilflags #['GLB2']
def generic_alternative_mng_test(project, lucode, mgtid):
	"""
	test for generic application of alternative management for hru
	"""
	mgtdata = project.alternative_managements[mgtid].data.get(lucode)
	mgtdata_base = project.mgtproj.data.get(lucode)
	result = mgtdata != mgtdata_base
	return result

def combined_testfunction_and(functionlist):
	def _(hru, **x):
		result = True
		for f in functionlist:
			result=result and f(hru, **x)
		return result
	return _

def generic_alternative_mng_test_hru(hru, mgtid, **x):
	return generic_alternative_mng_test(hru.catchment.watershed.project, hru.landuse.code, mgtid)

def get_testfunction_fromgeneric(testfunction):
	f = generic_alternative_mng_test_hru
	if testfunction is not None:
		f = combined_testfunction_and([generic_alternative_mng_test_hru, testfunction])
	return f

def testlanduse_list(hru, **x):
	if 'landuse_list' in x:
		return len(x['landuse_list'])==0 or hru.landuse.code in x['landuse_list']
	return True
def testSoillist(hru, **x):
	if 'soillist' in x:
		return len(x['soillist'])==0 or hru.soil.code in x['soillist']
	return True
genericFilter=combined_testfunction_and([testlanduse_list, testSoillist])


def apply_alternative_management(hru, mgtid, **x):
	hru.cropmanagement = hru.catchment.watershed.project.alternative_managements[mgtid]

def combined_modifyfunction(functionlist):
	def _(hru, **x):
		for f in functionlist:
			f(hru, **x)
	return  _

def get_modifyfunction_fromgeneric(modifyfunction):
	f = apply_alternative_management
	if modifyfunction is not None:
		f = combined_modifyfunction([apply_alternative_management, modifyfunction])
	return f


def createObject(**fields):
	obj = lambda x: None
	for f in fields:
		setattr(obj, f, fields[f])
	return obj

# ## measure 2.2.Increase in livestock numbers
# settings.LIVESTOCK_TABLE["Table"] = "livestock_Data_Increased" 
class GrassedWaterWayForMeasures:
	mann = 0.05
	sed_co = 0.02
	dp = 0.75
	wd = 3
	len = 0.75
	slp = 0.035
	description = 'grassedww_measures'

class FilterStripForMeasures:
	fld_vfs = 10
	con_vfs = 0.5
	cha_q = 0.0
	description = 'filterstrip for measures'

class TileDrainForMeasures:
	dp = 1100.0
	t_fc = 24
	lag = 24
	rad = 15.0
	dist = 16000.0
	drain = 20.0
	pump = 1.042
	lat_ksat = 1.0


# class ManagedDrainageDecisionTable:
# 	drain_control_dtl = """name                     conds      alts      acts  	!open drains in spring and close in autumn
# control_drainage             2         2         2  
# var                        obj   obj_num           lim_var      lim_op     lim_const      		alt1    alt2     
# jday                       hru         0              null          -      65.00000         		=     	-      	!open drains on day 65
# jday                       hru         0              null          -     295.00000         		-       =      	!close drains on day 295
# act_typ                    obj   obj_num              name     option     const     const2    fp  	outcome           
# drain_control              hru         0       open_spring       null    1100.00000   1.00000   null  	y   n       
# drain_control              hru         0        close_fall       null       0.00000   1.00000   null  	n   y """




class ManagedDrainageDecisionTable:
	drain_control_dtl = """name                     conds      alts      acts       !open drains in spring and close in autumn
	control_drainage             3         2         2  
	var                        obj   obj_num           lim_var      lim_op     lim_const             alt1    alt2     
	jday                       hru         0              null          -      65.00000                 =       -       !open drains on day 65 (early March)
	jday                       hru         0              null          -     295.00000                 -       =       !close drains on day 295 (late October)
	jday                       hru         0              null          -       1.00000                 -       =       !close drains on day 1 (keep closed at year start)
	act_typ                    obj   obj_num              name     option        const     const2    fp  outcome           
	drain_control              hru         0       close_summer      null       0.00000   1.00000   null  y   n       
	drain_control              hru         0        open_fall        null    1100.00000   1.00000   null  n   y """

	drain_control_seasonal_dtl = """name                     conds      alts      acts       !open drains in spring and close after harvest - close in summer if low soil water and plant hu > 0.5
control_drainage             6         4         4  
var                        obj   obj_num           lim_var            lim_op     lim_const      alt1      alt2      alt3      alt4  
jday                       hru         0              null                 -      65.00000         =         -         -         -       !open drains on day 65
days_harv                  hru         0              null                 -      14.00000         -         >         -         -       !close drains 14 days after harvest
jday                       hru         0              null                 -     295.00000         -         >         -         -       !close drains on day 295
phu_plant                  hru         0              null                 -       0.50000         -         -         >         -       !plant heat units > 0.5 - check for summer closing
soil_water                 hru         0                fc                 *       0.50000         -         -         <         -       !sw < 0.5*fc - check for summer closing
phu_plant                  hru         0              null                 -       1.00000         -         -         -         >       !open when plant heat units > 1.0
act_typ                    obj   obj_num              name            option         const        const2                fp  outcome           
drain_control              hru         0       open_spring              null       1.00000       1.00000              null  y   n   n   n   
drain_control              hru         0        close_fall              null       0.00000       1.00000              null  n   y   n   n   
drain_control              hru         0      close_summer              null       0.00000       1.00000              null  n   n   y   n   
drain_control              hru         0       open_summer              null       1.00000       1.00000              null  n   n   n   y
"""

class FertilizerApplicationTypes(Enum):
	drill = "drill"
	broadcast = "broadcast"
	band = "band"
	foliar = "foliar"
	inject = "inject"
	aerial_liquid = "aerial_liquid"
	aerial_solid = "aerial_solid"
	side_dress = "side_dress"
	fertigate = "fertigate"
	basal = "basal"
	rope_wick = "rope_wick"
	tree_inject = "tree_inject"
	default = None

class FertilizerModificationSettings:
	fertCoefN = 1.0
	fertCoefP = 1.0
	fertMaxN = None
	fertMaxP = None
	fertMaxManure = None
	manureCoef = 1.0
	applicationType = FertilizerApplicationTypes.default

	def __init__(self, fertCoef = None, fertCoefN=1.0, fertCoefP=1.0, 
				 manureCoef=1.0, fertMaxN=None, fertMaxP=None,
				 fertMaxManure = None,
				 applicationType:FertilizerApplicationTypes = FertilizerApplicationTypes.default
				 ):
		if fertCoef is None:
			self.fertCoefN = fertCoefN
			self.fertCoefP = fertCoefP
			self.manureCoef = manureCoef
		else:
			self.fertCoefN = fertCoef
			self.fertCoefP = fertCoef
			self.manureCoef = fertCoef
		self.fertMaxN = fertMaxN
		self.fertMaxP = fertMaxP
		self.fertMaxManure = fertMaxManure
		self.applicationType = applicationType.value if applicationType is not None else FertilizerApplicationTypes.default


def IsAgricultural(hru, **x):
	return management.IsAgricultural(hru)
def changefertilization(hru, fertilizersettings: FertilizerModificationSettings, **x):
	hru.fertcoefN = fertilizersettings.fertCoefN
	hru.fertcoefP = fertilizersettings.fertCoefP
	hru.fertMaxN = fertilizersettings.fertMaxN
	hru.fertMaxP = fertilizersettings.fertMaxP
	hru.fertMaxManure = fertilizersettings.fertMaxManure
	hru.manurecoef = fertilizersettings.manureCoef
	hru.fertApplicationType = fertilizersettings.applicationType

def addgrassedwaterway(hru, grassedwaterway, **x):
	hru.grassedwaterway = grassedwaterway
def addfilterstrip(hru, filterstrip, **x):
	hru.filterstrip = filterstrip
def addtiledrain(hru, tiledrain, **x):
	hru.tiledrain = tiledrain
def addmanageddrainage(hru, tiledraindecisiontable, **x):
	hru.tiledraindecisiontable = tiledraindecisiontable

conversiondefaultLUCodes = {
 settings.groupCodeAgriculture: "WWHT",
 settings.groupCodePasture: "WPAS",
 settings.groupCodeForest: "FRST",
 settings.groupCodeUrban: "URLD",
 settings.groupCodeWetland: "WETL",
 settings.groupCodeBarren: "BARR",
 settings.groupCodeWater: "WATR",
}
class LUConversionGroups(NamedTuple):
	group_code_source: str
	group_code_dest: str
class LUConversion(NamedTuple):
	lucode_source: str
	lucode_dest: str

def testLanduseGroupChange(hru, conversion: LUConversionGroups, **x):
	defaultmgtproj = hru.catchment.watershed.project.mgtproj
	mgtproj = defaultmgtproj if hru.cropmanagement is None else hru.cropmanagement
	mgtdata = mgtproj.data[hru.landuse.code]
	groupcode = mgtdata.luclass.upper()
	return groupcode == conversion.group_code_source
def changeGroupLanduseCode(hru, conversion: LUConversionGroups, **x):
	newcode = conversiondefaultLUCodes[conversion.group_code_dest]
	hru.landuse = hru.catchment.watershed.project.landusecodes[newcode]
def testLanduseChange(hru, conversion: LUConversion, **x):
	return hru.landuse.code == conversion.lucode_source
def changeLanduseCode(hru, conversion: LUConversion, **x):
	hru.landuse = hru.catchment.watershed.project.landusecodes[conversion.lucode_dest]

def changeToWetlands(hru, ConversionToWetlands, **x):
	pass

def GetTestFunctionFromListOfAlternatives(listofalternatives):
	result = None
	for a in listofalternatives:
		if 'testfunction' in a:
			result = a['testfunction']
			break
	return result
def GetModifyFunctionFromListOfAlternatives(listofalternatives):
	result = None
	for a in listofalternatives:
		if 'modifyfunction' in a:
			if result is None:
				result = a['modifyfunction']
			else:
				result = combined_modifyfunction(result, a['modifyfunction'])
	return result



# how to treat implementation fractions in case <1.0
class HruFractionType(Enum):
	split = "split" # split each eligible hru into two with areas according to fraction_to_implement
	first = "first" # apply measure to first hrus  in the list whose area is less than total area*fraction_to_implement
	shuffle = "shuffle" # apply measure to random hrus in the list whose area is less than total area*fraction_to_implement

def generic_implement_measure(project, hruset, newhruid, fraction_to_implement,
							  fractiontype: HruFractionType,
							  testfunction=None,
							  modifyfunction=None, **parameters ):
	"""
	generic implementation of measure implementation by splitting of HRU
	hruset is the set containing original THRU object for splitting
	newhruid - starting hruid for new hrus
	testfunction => def(hru, **parameters) => boolean
	fraction_to_implement - fraction of area of eligible hrus of necessary application
	modifyfunction => def(hru, **parameters) function how to modify new hrus
	return - next possible newhruid
	"""
	a_implementable = 0.0
## calculate possible implementation area by testing which hrus are eligible for appplication
	## prepare list of original hrus that are eligible for implementation
	hrus = []
	for hru in hruset:
		if testfunction is None or testfunction(hru, **parameters):
			hrus.append(hru)
			a_implementable+=hru.effective_area
	# area on which measure need to be implemented
	area_for_implementation = a_implementable * fraction_to_implement
	if fractiontype == HruFractionType.shuffle:
		# randomly shuffle the list of eligible hrus
		import random
		random.shuffle(hrus)
	implemented_area = 0.0
	area_tolerance = 10000 # m^2
	print('Area for implementation',area_for_implementation/10000)
	if a_implementable>0.0:
		for hru in hrus:
				if implemented_area < area_for_implementation - area_tolerance: # do not apply measure if remaining part is less than area_tolerance to avoid splitting to small parts
					#print('HRU for implementation:', hru.effective_area/10000)
					if fraction_to_implement<1.0:
							if fractiontype in [HruFractionType.first, HruFractionType.shuffle] and implemented_area + hru.effective_area <= area_for_implementation+area_tolerance: # apply measure for also for hru if its area is greater by area_tolerance than remaining part to avoid splitting to small parts
									# apply measure to original hru
									#print('Change whole HRU', hru.effective_area / 10000)
									newhru = hru
							else:
								if fractiontype == HruFractionType.split:
									fraction = fraction_to_implement
								else:
									# leftover from fractiontypes first and randomize
									arearemaining = (area_for_implementation - implemented_area)
									fraction = arearemaining/hru.effective_area
								if fraction>0.0:
									## split hru
									newhru	= hru.__copy__()
									newhru.id = newhruid
									project.HRUs[newhru.id] = newhru
									newhruid += 1
									newhru.area = fraction * hru.area
									hru.area = (1-fraction)* hru.area
									newhru.effective_area = fraction * hru.effective_area
									hru.effective_area = (1-fraction)* hru.effective_area
									#print('Split HRU', newhru.effective_area/10000, hru.effective_area / 10000)
									hru.catchment.appendHRU(newhru)
								else:
									newhru = None
					else:
						## if implementation fraction is 1.0 apply measure to original hru
						#print('Change whole HRU', hru.effective_area / 10000)
						newhru = hru
					if newhru is not None:
						if modifyfunction is not None:
							modifyfunction(newhru, **parameters)
						implemented_area += newhru.effective_area
						#print('Area implemented', implemented_area/10000)
	print('Area implemented', implemented_area / 10000)
	del hrus
	return newhruid,implemented_area,a_implementable

#class LUConversionsType(NamedTuple):
#	group_code_source: str
#	group_code_dest: str 
#	percent_from_source:float
# def preprocessConversionList(conversions: List[LUConversionGroupType]) -> List[LUConversionsType]:
#     '''
#     convert conversion list to sequential conversion list by correcting application fractions to sequential applications
#     '''
#     groups = {}
#     for c in conversions:
#         if c.group_code_source not in groups:
#             groups[c.group_code_source] = []
#         groups[c.group_code_source].append(c)
#     result = []
#     for g, clist in groups.items():
#         tot = 1.0
#         for c in clist:
#             if tot <= 0: break
#             resulting_fraction = c.fraction_from_source / tot
#             result.append(LUConversionsType(c.group_code_source, c.group_code_dest, resulting_fraction))
#             tot = tot - c.fraction_from_source
#     return result

def ApplyMeasureToCatchment(measuredefinition:HRULevelMeasure, cment, application_fraction,
							fractiontype: HruFractionType = HruFractionType.first,
							**x):
	testfunction = measuredefinition.testfunction
	modifyfunction = measuredefinition.modifyfunction
	mgtid = measuredefinition.mgtid
	print(measuredefinition, mgtid)
	if mgtid is not None:
		management.LoadAlternativeManagement(cment.watershed.project, mgtid, measuredefinition)

	max_old_HRU_ID = cment.watershed.project.maxHRUid()
	newhruid = max_old_HRU_ID + 1
	newhruid, _, _ = generic_implement_measure(cment.watershed.project,
											   cment.HRUs, newhruid, application_fraction,
											   fractiontype,
											   testfunction=testfunction,
											   modifyfunction=modifyfunction,
											   mgtid = mgtid,
											   **x)
	cment.watershed.renumberHRUs()
	return
