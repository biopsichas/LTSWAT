# -*- coding: utf-8 -*-
import os
import arcpy
import copy
import tableofcolumn
import settings
import catchments
import management
#Complete measures register ( dictionary )
MeasuresRegister=dict()
#import MeasuresSettings
import measures

alternative_managements = {}
light_soil_flags = {} ## dict by soil name, True  - light, false - heavy
catchments_at_risk = set() ## ids of catchment in water bodies at risk

def LoadMeasureData(project):
    """
    function loads measure related data from information sources and stores in variables of module ApplyMeasures
    It should be called once before optimization starts
    """
    global catchments_at_risk, light_soil_flags, alternative_managements

    management.LoadAlternativeManagements(project,
                               MeasuresSettings.measures_alternative_management_tables,
                               MeasuresSettings.measures_alternative_LU_tables,
                               alternative_managements)
    # alternative_managements.clear()
    # alternativeIDs = set()
    # alternativeIDs.update([mid for mid in MeasuresSettings.measures_alternative_management_tables])
    # alternativeIDs.update([mid for mid in MeasuresSettings.measures_alternative_LU_tables])
    #
    # for mid in alternativeIDs:
    #     mng_alternative = copy.copy(project.mgtproj)
    #     tab = MeasuresSettings.measures_alternative_management_tables.get(mid)
    #     if tab != None:
    #         mng_alternative.PLANTMGT_TABLE = tab
    #     tab = MeasuresSettings.measures_alternative_LU_tables.get(mid)
    #     if tab != None:
    #         mng_alternative.PLANTLUCLASSES_TABLE = tab
    #     ## read from DB
    #     if mng_alternative.AlternativeManagementFromDB():
    #         alternative_managements[mid] = mng_alternative

    light_soil_flags.clear()
    if arcpy.Exists(MeasuresSettings.measures_light_heavy_soil_table):
        rows = arcpy.SearchCursor(MeasuresSettings.measures_light_heavy_soil_table)
        for row in rows:
            soilname = row.SNAM
            isLight = row.Lightheavy.strip() == 'L'
            light_soil_flags[soilname.upper()] = isLight

    catchments_at_risk = baseline_measures.read_catchments_atrisk(baseline_measures.measure_25_fc_catchments_wb_atrisk)
#    print catchments_at_risk
#    print 1269 in catchments_at_risk

def SaveBaselineHRU(hru):
    """
    function adds information necessary to restore baseline situation into hru
    """
    hru.orig_landuse = hru.landuse
    hru.orig_cropmng  = hru.cropmanagement

def RestoreBaselineHRU(hru):
    """
    function restores baseline situation into hru
    """
#    print hru.id, hru.landuse.code
    hru.landuse = hru.orig_landuse
    hru.cropmanagement = hru.orig_cropmng
    if hasattr(hru, "bufferstripwidth"):
        del hru.bufferstripwidth                
    if hasattr(hru, "fertcoef"):
        del hru.fertcoef                
    if hasattr(hru, "manurecoef"):
        del hru.manurecoef                

def SaveBaseline(project):
    """
    function adds information necessary to restore baseline situation into all HRUs of the project
    """
    for hru in project.HRUs.values():
        SaveBaselineHRU(hru)

def RestoreBaselineWatershed(watershed):
    """
    function restores baseline situation into all HRUs of the project
    """
    for cment in watershed.catchments:
        for hru in cment.HRUs:
            RestoreBaselineHRU(hru)

def RestoreBaseline(project):
    """
    function restores baseline situation into all HRUs of the project
    """
    for hru in project.HRUs.values():
        RestoreBaselineHRU(hru)
                                
def generic_alternative_mng_test(hru, mgtid):
    """
    test for generic application of alternative management for hru
    """
    mgtdata = alternative_managements[mgtid].data.get(hru.landuse.code)
    mgtdata_base = hru.catchment.watershed.project.mgtproj.data.get(hru.landuse.code)
    result = mgtdata != mgtdata_base
    return result

def generic_alternative_mng(hru, mgtid):
    """
    generic application of alternative management for hru
    """
    mgtdata = alternative_managements[mgtid].data.get(hru.landuse.code)
    mgtdata_base = hru.catchment.watershed.project.mgtproj.data.get(hru.landuse.code)
    result = mgtdata != mgtdata_base
    if result:
#        print "M:", mgtid, hru.id, hru.landuse.code
        hru.cropmanagement = alternative_managements[mgtid]
    return result


def measure_0(hru):
    """
    None measure
    """
    return True


def measure_1(hru):
    """
    catch crops
    """
    return generic_alternative_mng(hru, 1)

def measure_2(hru):
    """
    plant cover in winter
    """
    return generic_alternative_mng(hru, 2)

def measure_3(hru):
    """
    planting of winter crops
    """
    return generic_alternative_mng(hru, 3)

def measure_4(hru):
    """
    crop rotation
    """
    return generic_alternative_mng(hru, 4)

def measure_8(hru):
    """
    no-plough technology
    """
    return generic_alternative_mng(hru, 8)

def measure_9(hru):
    """
    Substituting autumn ploughing with spring ploughing
    """
    result = light_soil_flags.get(hru.soil.code.upper()) == True ## could be None!!
    if result:
        result=generic_alternative_mng(hru, 9)
    return result

def measure_10(hru):
    """
    Postponing of sod ploughing to late autumn
    """
    result = light_soil_flags.get(hru.soil.code.upper()) == True ## could be None!!
    if result:
        result = generic_alternative_mng(hru, 10)
    return result

measure_5_bufwidth = 5.0 ## additional buffer width for measure 5                        
def measure_5(hru):
    """
    buffer zones
    """
    result = management.IsAgricultural(hru)
    if result:
        hru.bufferstripwidth = hru.catchment.bufferstripwidth + measure_5_bufwidth                                     
    return result                                                                    

measure_6_fertreduction = 0.1 ## reduction fraction of fertilizer for measure 6
def measure_6(hru):
    """
    reduced fertilization
    """
    result = management.IsAgricultural(hru)
    if result:
        hru.fertcoef = 1 - measure_6_fertreduction
        hru.manurecoef = 1 - measure_6_fertreduction
    return result                                                                    

measure_7_fertreduction = 0.3 ## reduction fraction of fertilizer for measure 7
def measure_7(hru):
    """
    limited fertilization on high risk areas
    """
    result = (hru.catchment.id in catchments_at_risk) and management.IsAgricultural(hru)
#    print catchments_at_risk
#    print hru.landuse.code, hru.catchment.id, (hru.catchment.id in catchments_at_risk), IsAgricultural(hru), result
    if result:
        hru.fertcoef = 1 - measure_7_fertreduction
        hru.manurecoef = 1 - measure_7_fertreduction
    return result

measure_11_landuse_perennial_pastures = "WPAS" ## perennial pasture code for measure 11
def measure_11(hru):
    """
    converting arable to perennial grasslands
    """
    result = management.IsArable(hru)
    if result:
        hru.landuse = hru.catchment.watershed.project.landusecodes[measure_11_landuse_perennial_pastures]
    return result                                                                    

measure_12_landuse_forest = "FRST" ## forest code for measure 12
def measure_12(hru):
    """
    converting agricultural and grasslands to forest
    """
    result = management.IsAgricultural(hru)
    if result:
        hru.landuse = hru.catchment.watershed.project.landusecodes[measure_12_landuse_forest]
    return result                                                                    

def ApplyMeasures(watershed, HRU_measures_list):
    """
    HRU_measures_list =[ [THRU object, measure ID, measure is applicable to particular HRU],[],...]
    """

    for i in HRU_measures_list:
        hru = i[0]
        mid = MeasuresRegister[i[1]]
        applicable = False
        allfunc = mid.MeasureFunctions
        if allfunc != None:
            sumlist = sum([f(hru) for f in allfunc])
            applicable = sumlist==len(allfunc)
            if not applicable and sumlist>0:
               RestoreBaselineHRU(hru)
        i[2] = applicable

class Measure:
    def __init__(self,ID,CompleteMeasureDict, msettings):
        self.__doc__=msettings.get("Decsription") if msettings.get("Decsription") else ""
        self._ID=ID if ID!=None else None
        MeasuresRegister.update({self._ID:self})
        self.Name=msettings.get("Name") if msettings.get("Name")!=None else "Measure_{0}".format(self._ID)
        self.JoinedMeasures=msettings.get("JoinedMeasures") if msettings.get("JoinedMeasures")!=None else []
        self.Cost=msettings.get("Cost") if msettings.get("Cost")!=None else 0.0
        jml=[]
        if len(self.JoinedMeasures)==0:
           jml.append(self)
        for m in self.JoinedMeasures:
            v = MeasuresRegister.get(m)
            if v!=None:
                self.Cost+=v.Cost
                jml.append(v)
            else:
                print(("Check measure ID:{0} - {1}".format(self._ID, self.Name)))
        self.JoinedMeasures = jml
    ## get defined measure functions
        ml = globals()
        allfunc = []
        for meas in self.JoinedMeasures:
            mfname = "measure_"+str(meas.ID)
            func = ml.get(mfname)
            if func is not None:
                allfunc.append(func)
        self.MeasureFunctions = allfunc if len(allfunc)==len(self.JoinedMeasures) else None

    def getID(self):
        return self._ID

    ID = property(fget=getID,doc="Read only measure unicue indentifer")

    def getCost(self,HRUid):
        return self.Cost  


for i in range(len(MeasuresSettings.measuresoptions)):
    Measure(i,MeasuresRegister,MeasuresSettings.measuresoptions[i])

#Measures for optimization (selected by user)
#SelectedMeasures=[m for m in MeasuresRegister.values()]
SelectedMeasures=[MeasuresRegister[i] for i in MeasuresSettings.SelectedMeasures]
SelectedMeasures=sorted(SelectedMeasures,key=lambda x:x.ID)


