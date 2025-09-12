import config,settings
import os,sys, shutil, uuid, datetime, configparser
import zipfile
import tableofcolumn
import catchments
import result_processing
import RunExe
import ApplyMeasures
import CalcHistory
import calculation
import OptimizationSettings
import mdbSetup
from CalcThreads import *

import LogFile
import traceback


def RemoveSWATFiles(project, watershednamelist = []):
	import SelectRegion
	SelectRegion.SelectByName(project, watershednamelist)
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		print((wsh.CalcHistory.WatershedFolders.ResultDirectory))
		wsh.CalcHistory.WatershedFolders.ClearSWATCalcFolder()


def CopyHistoryTo(destinationDir, project, watershednamelist = []):
	import SelectRegion
	SelectRegion.SelectByName(project, watershednamelist)
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		projDir = wsh.ProjectName()
		destDir = "{setupsDir}{projDir}/{subdir1}/{subdir2}/{histf}".format(
			setupsDir=destinationDir, 
			projDir=projDir, 
			subdir1=settings.defaultResSubDir ,
			subdir2=settings.defaultCaseSubDir ,
			histf=settings.HistFolder)
		print( destDir )
		if not os.path.exists(destDir):
			os.makedirs(destDir)
		for root, dirs, files in os.walk(wsh.CalcHistory.WatershedFolders.HistoryDir, topdown=True):
			for name in files:
				dst = destDir+ "/" + name
				shutil.copyfile(os.path.join(root, name), dst)

def prepareHRU_measures_list(watershed):
	"""
	Prepare list for ApplyMeasures.ApplyMeasures function
	:param watershed: catchment.TWatershed object
	:return: list of [catchment.THRU object, measure ID, measure is applicable to particular HRU]
	"""
	HRUidobj=dict()
	for cment in watershed.catchments:
		for hru in cment.HRUs:
			HRUidobj.update({hru.id: hru})
	HRUID=watershed.CalcHistory.CurrentRecord.WatershedHRUtable.getCol("HRU").Data
	measures=watershed.CalcHistory.CurrentRecord.WatershedHRUtable.getCol("Measure").Data
	HRU_measures_list=list()
	for i in range(len(HRUID)):
		HRU_measures_list.append( [HRUidobj[HRUID[i]], measures[i], None] )
	return HRU_measures_list

def UpdateHRUHistoryTable(watershed, HRU_measures_list):
	"""
	Update CalcHistory.CurrentRecord.WatershedHRUtable "Applicable" column
	:param watershed: catchment.TWatershed object
	:param HRU_measures_list: list prepared in prepareHRU_measures_list
	:return:
	"""
	HRUht=watershed.CalcHistory.CurrentRecord.WatershedHRUtable
	HRUht.UpdateRowIndex()
	applicable=HRUht.getCol("Applicable").Data
	for hruObj,smid,appl in HRU_measures_list:
		i=HRUht.RowIndex.get(hruObj.id)
		if i is not None:
			applicable[i]=int(appl) if appl is not None else None
def SafeRemove(FileName):
	res = True
	if os.path.exists(FileName):
		if wait_for_file(FileName):
			res = False
		else:
			os.remove(FileName)
			res = True
	return res

def SafeMove(srcFileName,destFileName):
	wait_time=0.02
	wait_time_count=500
	n=0
	res = False
	while (n<wait_time_count):
		try:
			import subprocess
			subprocess.check_call('cmd /c move /Y {src} {dst} 1>nul 2>&1'.format(src=os.path.abspath(srcFileName), dst=os.path.abspath(destFileName)))
			res = True
			return res
		except:
#			traceback.print_exc()
			pass
		time.sleep(wait_time)
		n +=1
	return res

def PrepareInletsArchive(watershed):
	import ArchiveInlets
	watershed.CalcHistory.CurrentRecord.UpstreamWatershedsTable.BaselineFromPredecessors()
	watershed.CalcHistory.CurrentRecord.RestoreUpstreamNeighbourWatout()
	fnl = watershed.PrepareInlets()
	inlarch = ArchiveInlets.InletsArchive(fnl)
	inlarch.packBaseline()
	watershed.CalcHistory.CurrentRecord.UpstreamWatershedsTable.BestFromPredecessors()
	watershed.CalcHistory.CurrentRecord.RestoreUpstreamNeighbourWatout()
	watershed.PrepareInlets()
	inlarch.packBest()
	return inlarch

def RestoreBestSWATProjectFromHistory(watershed):
	with optimization_rlock:
		import initializeSetups
		initializeSetups.initializeSetups(watershed.project, False, watershednamelist = [watershed.ProjectName()])
		watershed.CalcHistory.CurrentRecord.Load(watershed.CalcHistory.Summary.BestCalc, False)
#		watershed.CalcHistory.CurrentRecord.RestoreUpstreamNeighbourWatout()
		ApplyMeasures.RestoreBaselineWatershed(watershed)
		HRU_measures_list=prepareHRU_measures_list(watershed)
		ApplyMeasures.ApplyMeasures(watershed, HRU_measures_list)
		OptimizationSettings.DailyOutput()
		mdbSetup.fill_and_write_SWAT_setups(watershed.project,
											watershednamelist=[watershed.ProjectName()], actionlist=[])
	rc = watershed.CalculateBySWAT(PrepareInlets=True, MaxExeTime=600, stdout=sys.stdout, stderr=sys.stderr)
	if rc == 1:
		raise NameError("CalculateBySWAT timed out {0}".format(watershed.ProjectName()))
	elif rc != 0:
		raise NameError("CalculateBySWAT error {0}".format(watershed.ProjectName()))
	return

def CalculateLoadAndConcBySWAT(watershed, stdout=sys.stdout,calcType=CalcHistory.CalcType.BaseLine, OptimizedBaseline=False, restoreUpstream=True):
	"""
	Calculate watershed by SWAT
	:param watershed:
	:param stdout:
	:param calcType:
	:param restoreUpstream: 0 do not restore, 1 RestoreUpstreamNeighbourWatout and call PrepareInlets, 2 restore from archive
	:return: HRU_measures_list with filled applicable field
	"""
	# vispirms rekinam yearly, lai iegutu loads
	# taisam loads kopiju - output.yearly.hru
	#
	HRU_measures_list=prepareHRU_measures_list(watershed)
	if not OptimizedBaseline:
		ApplyMeasures.RestoreBaselineWatershed(watershed)
	else:
		for l in HRU_measures_list:
			l[2] = True
	with optimization_rlock:
		#if (calcType!=CalcHistory.CalcType.BaseLine)and(calcType!=CalcHistory.CalcType.ZeroMeasure):
		if not OptimizedBaseline:
			ApplyMeasures.ApplyMeasures(watershed, HRU_measures_list)
		OptimizationSettings.YearlyOutput()
		mdbSetup.fill_and_write_SWAT_setups(watershed.project,
											watershednamelist=[watershed.ProjectName()], actionlist=[])
	prepareInlets = True
	if isinstance(restoreUpstream,bool):
		prepareInlets = restoreUpstream
		with optimization_rlock:
			if restoreUpstream:
				watershed.CalcHistory.RestoreUpstreamNeighbourWatout(ReadBaseline=calcType == CalcHistory.CalcType.BaseLine)
	else:
		import ArchiveInlets
		if isinstance(restoreUpstream, ArchiveInlets.InletsArchive):
			prepareInlets = False
			if calcType == CalcHistory.CalcType.BaseLine:
				restoreUpstream.unpackBaseline()
			else:
				restoreUpstream.unpackBest()
	MaxExecutionTime = 600 if not hasattr(settings,"MaxExecutionTimeForSWAT") else settings.MaxExecutionTimeForSWAT
	rc = watershed.CalculateBySWAT(	PrepareInlets=prepareInlets, MaxExeTime=MaxExecutionTime, stdout=stdout, stderr=sys.stderr)
	if rc == 1:
		raise NameError("CalculateBySWAT timed out {0}".format(watershed.ProjectName()))
	elif rc != 0:
		raise NameError("CalculateBySWAT error {0}".format(watershed.ProjectName()))
	
	output_hru_dst = watershed.CalcHistory.WatershedFolders.ResultDirectory + "/output.yearly.hru"
	output_hru_src = watershed.CalcHistory.WatershedFolders.ResultDirectory + "/output.hru"

	if not SafeRemove(output_hru_dst):
		raise NameError("File lock timed out {0},{}".format(watershed.ProjectName(),output_hru_dst))	
	if not SafeMove(output_hru_src, output_hru_dst):
		raise NameError("File lock timed out {0},{1}".format(watershed.ProjectName(),output_hru_src))

	# rekiman daily , lai iegutu koncentracijas
	with optimization_rlock:
		OptimizationSettings.DailyOutput()
		mdbSetup.fill_and_write_SWAT_setups(watershed.project,
											watershednamelist=[watershed.ProjectName()],
											actionlist=["SetSimulationPeriod",
															"SetDefaultCoefficients",
															"updateRegionalCoefficients"],
											typestosave=["CIO"])
	rc = watershed.CalculateBySWAT(PrepareInlets=False, MaxExeTime=MaxExecutionTime, stdout=stdout, stderr=sys.stderr)
	if rc == 1:
		raise NameError("CalculateBySWAT timed out {0}".format(watershed.ProjectName()))
	elif rc != 0:
		raise NameError("CalculateBySWAT error {0}".format(watershed.ProjectName()))
	
	if not SafeRemove(output_hru_src):
		raise NameError("File remove timed out {0},{1}".format(watershed.ProjectName(),output_hru_dst))
	if not SafeMove(output_hru_dst, output_hru_src):
		raise NameError("File move timed out {0},{1}".format(watershed.ProjectName(),output_hru_dst))
			
	return HRU_measures_list

def CalculateBaseline(watershed, setAsCalculated=False,OptimizedBaseline=False, RestoreUpstreamWatout=True):
	"""
	Apply baseline measure settings and calculate watershed by SWAT and store result in the history
	:param watershed: catchment.TWatershed object
	:return:
	"""
	res = True
	with optimization_rlock:
		starttime=datetime.datetime.now()
	calcType=CalcHistory.CalcType.BaseLine
	if watershed.CalcHistory.ReadBaselineSolution(RestoreWatout=False):
		print(("Loaded from history:{0}".format(watershed.ProjectName()) ))
	else:
		with optimization_rlock:
			watershed.CalcHistory.CurrentRecord=CalcHistory.HistoryRecord(watershed.CalcHistory.WatershedFolders)
			watershed.CalcHistory.CurrentRecord.WatershedHRUtable.SetMeasureForAllHRU(0)
			watershed.CalcHistory.CurrentRecord.UpstreamWatershedsTable.BaselineFromPredecessors()
		auuid=watershed.CalcHistory.ExistsInHistory()
		if auuid is not None:
			#watershed.CalcHistory.CurrentRecord.Load(auuid, False)
			#watershed.CalcHistory.Summary.MeasuresCalc.Update({measure.ID:uuid.UUID(auuid)})
			#watershed.CalcHistory.Summary.SaveSummary()
			watershed.CalcHistory.Summary.BaselineCalc = auuid
			watershed.CalcHistory.Summary.SaveSummary()
			print(( str(auuid) ))
			res = True
		else:
			FNULL = open(os.devnull, 'w')
			try:
				if RestoreUpstreamWatout==True:
					watershed.CalcHistory.CurrentRecord.RestoreUpstreamNeighbourWatout()
				HRU_measures_list=CalculateLoadAndConcBySWAT(watershed,
												stdout=FNULL,calcType=calcType,
												OptimizedBaseline=OptimizedBaseline,
												restoreUpstream=RestoreUpstreamWatout)
				UpdateHRUHistoryTable(watershed, HRU_measures_list)
				watershed.CalcHistory.PrepareAndSave(None,calcType, calcStatus="Baseline measures OK")
			except:
				with Output_rlock:
					traceback.print_exc()
					LogFile.WriteToLogFile("Error{0}\n{1}\n\n".format(watershed.ProjectName(), traceback.format_exc()))
					print(("Error calculating  watershed:{0}".format(watershed.ProjectName())))
				if setAsCalculated:
					with optimization_rlock:
						self.watershed.CalcHistory.ClearBaselineCalc()
						self.watershed.isCalculated = False
				LogFile.WriteToLogFile("{0}\tError\t{1}\t{2}\t{3}\n".format(watershed.ProjectName(),"Baseline measures", starttime, datetime.datetime.now()))
				res = False
			else:
				with Output_rlock:
					print(("Masure:::{0}\nMasure:::Finished calculation of watershed measure:{1}".format("Baseline measures",watershed.ProjectName() )))
				LogFile.WriteToLogFile("{0}\tOk\t{1}\t{2}\t{3}\n".format(watershed.ProjectName(),"Baseline measures", starttime, datetime.datetime.now()))
				if setAsCalculated:
					with optimization_rlock:
						watershed.isCalculated = True
				res = True
			finally:
				FNULL.close()
	return res

def CalculateMeasureSimple(watershed, measure, setAsCalculated=True):
	"""
	Apply measure settings and calculate watershed by SWAT and store result in the history
	:param watershed: catchment.TWatershed object
	:param measure:  ApplyMeasure.Measure object
	:return: None
	"""
	starttime=datetime.datetime.now()
	calcType=CalcHistory.CalcType.ZeroMeasure+measure.ID
	with optimization_rlock:
		watershed.CalcHistory.CurrentRecord=CalcHistory.HistoryRecord(watershed.CalcHistory.WatershedFolders)
		watershed.CalcHistory.CurrentRecord.WatershedHRUtable.SetMeasureForAllHRU(measure.ID)
	FNULL = open(os.devnull, 'w')
	try:
		CalculateLoadAndConcBySWAT(watershed, stdout=FNULL,calcType=calcType,OptimizedBaseline=False,restoreUpstream=False)
	except:
		with Output_rlock:
			traceback.print_exc()
			print(("Error calculating  watershed:{0}".format( watershed.ProjectName())))
		LogFile.WriteToLogFile("{0}\tError\t{1}\t{2}\t{3}\n{4}\n\n".format(
					watershed.ProjectName(),measure.Name,
					starttime, datetime.datetime.now(),
					traceback.format_exc()))
	else:
		with Output_rlock:
			print(("Masure:::{0}\nMasure:::Finished calculation of watershed measure:{1}".format(measure.Name,watershed.ProjectName())))
		LogFile.WriteToLogFile("{0}\tOk\t{1}\t{2}\t{3}\n".format(watershed.ProjectName(),measure.Name,starttime, datetime.datetime.now()))
		if setAsCalculated:
			with optimization_rlock:
				watershed.isCalculated = True
	finally:
		FNULL.close()

def CalculateMeasure(watershed, measure, setAsCalculated=False,RestoreUpstreamWatout = True):
	"""
	Apply measure settings and calculate watershed by SWAT and store result in the history
	:param watershed: catchment.TWatershed object
	:param measure:  ApplyMeasure.Measure object
	:return: is finished corectly
	"""
	result = False
	starttime=datetime.datetime.now()
	calcType=CalcHistory.CalcType.ZeroMeasure+measure.ID
	with optimization_rlock:
		watershed.CalcHistory.CurrentRecord=CalcHistory.HistoryRecord(watershed.CalcHistory.WatershedFolders)
		watershed.CalcHistory.CurrentRecord.WatershedHRUtable.SetMeasureForAllHRU(measure.ID)
		watershed.CalcHistory.CurrentRecord.UpstreamWatershedsTable.BestFromPredecessors()
	auuid=watershed.CalcHistory.ExistsInHistory()
	if auuid!=None:
		#watershed.CalcHistory.CurrentRecord.Load(exuuid, False)
		watershed.CalcHistory.Summary.MeasuresCalc.update({measure.ID: auuid })
		watershed.CalcHistory.Summary.SaveSummary()
		result = True
	else:
		FNULL = open(os.devnull, 'w')
		try:
			if RestoreUpstreamWatout==True:
				watershed.CalcHistory.CurrentRecord.RestoreUpstreamNeighbourWatout()
			HRU_measures_list=CalculateLoadAndConcBySWAT(watershed,
														 stdout=FNULL,
														 calcType=calcType,
														 restoreUpstream=RestoreUpstreamWatout)
			UpdateHRUHistoryTable(watershed, HRU_measures_list)
			watershed.CalcHistory.PrepareAndSave(
					None,calcType, calcStatus="Optimization:measure {0} OK".format(measure.Name))
		except:
			with Output_rlock:
				traceback.print_exc()
				print(("Error calculating  watershed:{0}".format( watershed.ProjectName())))
			watershed.CalcHistory.Summary.CurrentStatus = "Measure {0} calc.Error".format(measure.Name)
			watershed.CalcHistory.Summary.SaveSummary()
			LogFile.WriteToLogFile("{0}\tError\t{1}\t{2}\t{3}\n{4}\n\n".format(
				watershed.ProjectName(),measure.Name,
				starttime, datetime.datetime.now(),
				traceback.format_exc()))
		else:
			result = True
			with Output_rlock:
				print(("Measure:::{0}\nMeasure:::Finished calculation of watershed measure:{1}".format(measure.Name,watershed.ProjectName())))
			LogFile.WriteToLogFile("{0}\tOk\t{1}\t{2}\t{3}\n".format(watershed.ProjectName(),measure.Name,starttime, datetime.datetime.now()))
			if setAsCalculated:
				with optimization_rlock:
					watershed.isCalculated = True
		finally:
			FNULL.close()
	return result

def CalculateMeasures(watershed, setAsCalculated=False, RestoreUpstreamWatout=True):
	"""
	Apply all selected measures settings and calculate by watershed
	:param watershed: catchment.TWatershed object
	:return: succesifuly finished
	"""

	result = True
	restoreUpstreamWatout = True
	for i in range(len(ApplyMeasures.SelectedMeasures)):
		msr=ApplyMeasures.SelectedMeasures[i]
		if isinstance(RestoreUpstreamWatout, bool):
			restoreUpstreamWatout = i==0
		else:
			restoreUpstreamWatout = RestoreUpstreamWatout
		if not CalculateMeasure(watershed, msr,setAsCalculated,RestoreUpstreamWatout=restoreUpstreamWatout):
			if not CalculateMeasure(watershed, msr,setAsCalculated,RestoreUpstreamWatout=restoreUpstreamWatout):
				result = False
				break
	return result


def CalculateSolution(watershed, HRUMeasureIDDict,ParetoPointNr, setAsCalculated=False, RestoreUpstreamWatout = True):
	"""
	Apply measure settings and calculate watershed by SWAT and store result in the history
	:param watershed: catchment.TWatershed object
	:param measure:  ApplyMeasure.Measure object
	:return: None
	"""
	NNO3Conc=None
	starttime=datetime.datetime.now()
	calcType=CalcHistory.CalcType.Pareto+ParetoPointNr
	with optimization_rlock:
		watershed.CalcHistory.CurrentRecord=CalcHistory.HistoryRecord(watershed.CalcHistory.WatershedFolders)
		watershed.CalcHistory.CurrentRecord.WatershedHRUtable.SetMeasureForAllHRU(0)
		watershed.CalcHistory.CurrentRecord.WatershedHRUtable.UpdateRowIndex()
		M = watershed.CalcHistory.CurrentRecord.WatershedHRUtable.getCol("Measure").Data
		for k,v in list(HRUMeasureIDDict.items()):
			Nr = watershed.CalcHistory.CurrentRecord.WatershedHRUtable.RowIndex[k]
			M[Nr] = v
		watershed.CalcHistory.CurrentRecord.UpstreamWatershedsTable.BestFromPredecessors()
	auuid=watershed.CalcHistory.ExistsInHistory()
	if auuid is not None:
		watershed.CalcHistory.CurrentRecord.Load(auuid, False)
		if auuid not in list(watershed.CalcHistory.Summary.ParetoCalc.values()):
			watershed.CalcHistory.Summary.ParetoCalc.update({len(watershed.CalcHistory.Summary.ParetoCalc):auuid})
			watershed.CalcHistory.Summary.SaveSummary()
		NNO3Conc = watershed.CalcHistory.CurrentRecord.NNO3
	else:
		FNULL = open(os.devnull, 'w')
		try:
			if RestoreUpstreamWatout==True:
				watershed.CalcHistory.CurrentRecord.RestoreUpstreamNeighbourWatout()
			HRU_measures_list=CalculateLoadAndConcBySWAT(watershed,
														 stdout=FNULL,
														 calcType=calcType,
														 restoreUpstream=RestoreUpstreamWatout)
			UpdateHRUHistoryTable(watershed, HRU_measures_list)
			watershed.CalcHistory.PrepareAndSave(
					None,calcType, calcStatus="Optimization:Pareto point {0} OK".format(ParetoPointNr))
			NNO3Conc = watershed.CalcHistory.CurrentRecord.NNO3
		except:
			NNO3Conc = None
			with Output_rlock:
				traceback.print_exc()
				print(("Error calculating  Pareto point:{0}".format( watershed.ProjectName())))

			watershed.CalcHistory.Summary.CurrentStatus = "Pareto point {0} calc.Error".format(ParetoPointNr)
			watershed.CalcHistory.Summary.SaveSummary()

			LogFile.WriteToLogFile("{0}\tError\t{1}\t{2}\t{3}\n{4}\n\n".format(
				watershed.ProjectName(),ParetoPointNr,
				starttime, datetime.datetime.now(),
				traceback.format_exc()))
		else:
			with Output_rlock:
				print(("Pareto point:::{0}\nPareto point:::Finished calculation of watershed:{1}".format(ParetoPointNr,watershed.ProjectName())))
			LogFile.WriteToLogFile("{0}\tOk PPNr\t{1}\t{2}\t{3}\n".format(watershed.ProjectName(),ParetoPointNr,starttime, datetime.datetime.now()))
			if setAsCalculated:
				with optimization_rlock:
					watershed.isCalculated = True
		finally:
			FNULL.close()
	return NNO3Conc

def CalculateAllSolutions(watershed, HRUMeasuresSolutions, setAsCalculated=False, RestoreUpstreamWatout=True):
	"""
	Apply all selected measures settings and calculate by watershed
	:param watershed: catchment.TWatershed object
	:param  HRUMeasuresSolutions: [({},()), (),()]
	:return:
	"""
	restoreUpstreamWatout = True
	for i in range(len(HRUMeasuresSolutions)):
		if isinstance(RestoreUpstreamWatout, bool):
			restoreUpstreamWatout = i==0
		else:
			restoreUpstreamWatout = RestoreUpstreamWatout
		HRUMeasuresSolutions[-i-1][2] = CalculateSolution(
			watershed=watershed,
			HRUMeasureIDDict=HRUMeasuresSolutions[-i-1][0],
			ParetoPointNr=i,
			setAsCalculated=setAsCalculated, 
			RestoreUpstreamWatout=restoreUpstreamWatout)
		HRUMeasuresSolutions[-i-1][3] = watershed.CalcHistory.CurrentRecord.CalcUUID
		HRUMeasuresSolutions[-i-1][4] = watershed.CalcHistory.CurrentRecord.isBabdWaterQuality()

def GetHRUMeasuresSolutionsFromHistory(histRecord):
	HRUMeasureIDDict = dict( list(zip( 
			histRecord.WatershedHRUtable.getCol("HRU").Data, 
			histRecord.WatershedHRUtable.getCol("Measure").Data )) )

def GetParetoCalcFromhistory(watershed):
	HRUMeasuresSolutions = []
	for k,calcuuid in list(watershed.CalcHistory.Summary.ParetoCalc.items()):
		watershed.CalcHistory.CurrentRecord.Load( CalcUUID=calcuuid, RestoreWatout=False)
		HRUM = GetHRUMeasuresSolutionsFromHistory(watershed.CalcHistory.CurrentRecord)
		HRUMeasuresSolutions.append([HRUM,
							   (watershed.CalcHistory.CurrentRecord.Cost,
								watershed.CalcHistory.CurrentRecord.NO3LoadReduction),
							   watershed.CalcHistory.CurrentRecord.NNO3, 
							   calcuuid, 
							   watershed.CalcHistory.CurrentRecord.isBabdWaterQuality()])
	return HRUMeasuresSolutions

def GetSolutionListFromMeasuresHistory(watershed):
	HRUMeasuresSolutions = []
	for k,calcuuid in list(watershed.CalcHistory.Summary.MeasuresCalc.items()):
		watershed.CalcHistory.CurrentRecord.Load( CalcUUID=calcuuid, RestoreWatout=False)
		HRUM = GetHRUMeasuresSolutionsFromHistory(watershed.CalcHistory.CurrentRecord)
		HRUMeasuresSolutions.append([HRUM,
							   (watershed.CalcHistory.CurrentRecord.Cost,
								watershed.CalcHistory.CurrentRecord.NO3LoadReduction),
							   watershed.CalcHistory.CurrentRecord.NNO3, 
							   calcuuid, 
							   watershed.CalcHistory.CurrentRecord.isBabdWaterQuality()])
	return HRUMeasuresSolutions

def SelectBestSolution(watershed, aHRUMeasuresSolutions):
	# only valid calculations are stored
	HRUMeasuresSolutions = [aHRUMeasuresSolutions[i] for i in range(len(aHRUMeasuresSolutions)) if aHRUMeasuresSolutions[i][2] is not None]
	# sorted by cost
	HRUMeasuresSolutions = sorted(HRUMeasuresSolutions,key = lambda x:x[1][0])
	
	resmessage = ""
	ss=""
	bestItem = None
	if hasattr(settings,"WaterQualityCriteria") and hasattr(settings,"QualitySafetyCriteria"):
		for i in range(len(HRUMeasuresSolutions)):
			if HRUMeasuresSolutions[i][2]<settings.QualitySafetyCriteria*settings.WaterQualityCriteria:
				bestItem = HRUMeasuresSolutions[i]
				ss="Optimization_finished "
				resmessage = ss + "Best solution cost,load red., NO3conc. ({0},{1},{2})".format(
					bestItem[1][0],
					bestItem[1][1],
					bestItem[2])			
				break
	if bestItem is None:
		for i in range(len(HRUMeasuresSolutions)):
			if (not HRUMeasuresSolutions[i][4]):
				bestItem = HRUMeasuresSolutions[i]
				ss="Optimization finished "
				resmessage = ss + "Best solution cost,load red., NO3conc. ({0},{1},{2})".format(
					bestItem[1][0],
					bestItem[1][1],
					bestItem[2])			
				break
	if bestItem is None:
		bestItem = min(HRUMeasuresSolutions,key = lambda x:x[2]) 
		if len(watershed.Predecessors) > 0:
			ss = "upstream optimisation necessary: "
		else:
			ss = "best possible solution applied: "
		resmessage = ss + "Best solution cost,load red., NO3conc. ({0},{1},{2})".format(
				bestItem[1][0],
				bestItem[1][1],
				bestItem[2])	
	if bestItem is not None:
		watershed.CalcHistory.Summary.BestCalc = bestItem[3]
		watershed.CalcHistory.Summary.BestCalcNNO3 = bestItem[2]
		watershed.CalcHistory.Summary.CurrentStatus = ss
		watershed.CalcHistory.Summary.Optimal = True
		watershed.CalcHistory.Summary.SaveSummary()
		s="{0}\tOk opt\t{1}\n".format(watershed.ProjectName(),resmessage)
		with Output_rlock:
			print(s) 
		LogFile.WriteToLogFile(s)
	return bestItem is not None
		
def GeneticOptimization(watershed):
	if watershed.CalcHistory.Summary.Optimal == True:
		with optimization_rlock:
			watershed.isCalculated = True
		return True

	inletsArchive = PrepareInletsArchive(watershed)
	LogFile.WriteToLogFile("Get project for opt{0}\n".format( watershed.ProjectName()))
	if (watershed.CalcHistory.Summary.BaselineCalc is None):
		if not CalculateBaseline(watershed=watershed, setAsCalculated=False,OptimizedBaseline=False, RestoreUpstreamWatout=inletsArchive):
			if not CalculateBaseline(watershed=watershed, setAsCalculated=False,OptimizedBaseline=False, RestoreUpstreamWatout=inletsArchive):
				return False
	#if not watershed.CalcHistory.isBabdWaterQuality():
	#	LogFile.WriteToLogFile("{0}:good water quality\n".format( watershed.ProjectName()))
	#	watershed.CalcHistory.Summary.CurrentStatus = "good water quality"
	#	watershed.CalcHistory.Summary.Optimal = True
	#	watershed.CalcHistory.Summary.SaveSummary()
	#	with optimization_rlock:
	#		watershed.isCalculated = True
	#	return True
	for m in ApplyMeasures.SelectedMeasures:
		if m.ID == 0:
			msr = m
			if not CalculateMeasure(watershed, msr,False,inletsArchive):
				if not CalculateMeasure(watershed, msr,False,inletsArchive):
					return False
			break
	if not watershed.CalcHistory.isBabdWaterQuality():
		LogFile.WriteToLogFile("{0}:good water quality\n".format( watershed.ProjectName()))
		watershed.CalcHistory.Summary.CurrentStatus = "good water quality"
		watershed.CalcHistory.Summary.Optimal = True
		watershed.CalcHistory.Summary.SaveSummary()
		with optimization_rlock:
			watershed.isCalculated = True
		return True

	if not CalculateMeasures(watershed,False,inletsArchive):
		s = "Error: could not calculate all measures for {0}\n".format(watershed.ProjectName())
		with Output_rlock:
			print(s)
		LogFile.WriteToLogFile(s)
		return False
	
	HRUmap,HRUlist = watershed.CalcHistory.PrepareCostLoadTable()
	if len(HRUlist)<1:
		resmessage = "There are NO applicable measures. Best possible solution applied"
		watershed.CalcHistory.Summary.CurrentStatus = resmessage
		watershed.CalcHistory.Summary.Optimal = True
		watershed.CalcHistory.Summary.SaveSummary()
		s="{0}\tOk opt\t{1}\n".format(watershed.ProjectName(),resmessage)
		with Output_rlock:
			print(s) 
		LogFile.WriteToLogFile(s)
		with optimization_rlock:
			watershed.isCalculated = True
		return True
	elif len(HRUlist)==1:
		HRUMeasuresSolutions = GetSolutionListFromMeasuresHistory(watershed)
		SelectBestSolution(watershed, HRUMeasuresSolutions)
		with optimization_rlock:
			watershed.isCalculated = True
		return True

	LogFile.WriteToLogFile("GA Table prepared{0}\n".format( watershed.ProjectName()))
	import ParetoFrontier as PrFr	
	gaoptopns = PrFr.GAParetoCurveSettings()
	for opname in list(gaoptopns.__dict__.keys()):
		if hasattr(settings,opname):
			setattr(gaoptopns, opname, getattr(settings, opname))
	GPC=PrFr.GeneticCalcParetoCurve(HRUmap,HRUlist,gaoptopns)
	GPC.EvaluateParetoFront()
	LogFile.WriteToLogFile("Pareto EvaluateParetoFront ok.\n{0}:{1}\n".format( watershed.ProjectName(), GPC.OptimisationInfo))
	
	if hasattr(settings,"SaveCompleteParetoPointsTable"):
		fn = settings.SaveCompleteParetoPointsTable
		if (fn is not None )and(fn != ""):			
			GPC.SaveParetoFront(watershed.CalcHistory.WatershedFolders.HistoryDir+"/"+fn)
	GPC.ReduceParetoFront()
	if hasattr(settings,"SaveParetoPointsTable"):
		fn = settings.SaveParetoPointsTable
		if (fn is not None )and(fn != ""):			
			GPC.SaveParetoFront(watershed.CalcHistory.WatershedFolders.HistoryDir+"/"+fn)
	
	with Output_rlock:
		print(( GPC.OptimisationInfo))

	LogFile.WriteToLogFile("Pareto calc.{0}:{1}\n".format( watershed.ProjectName(), GPC.OptimisationInfo))
	HRUMeasuresSolutions = GPC.GetHRUMeasuresDict()
	GPC = None
	
	CalculateAllSolutions(watershed, HRUMeasuresSolutions, setAsCalculated=False, RestoreUpstreamWatout = inletsArchive)
	
	if SelectBestSolution(watershed, HRUMeasuresSolutions):
		with optimization_rlock:
			watershed.isCalculated = True


class WatershedCalcThread(threading.Thread):
	def __init__(self,  aWatershed, aCalcLoop):
		super(WatershedCalcThread, self).__init__()
		self.watershed=aWatershed
		self.CalcLoop=aCalcLoop
		self.StartTime=time.clock()
	def run(self):
		with optimization_rlock:
			self.StartTime=time.clock()
			print(("Starting calculation of watershed:"+self.watershed.ProjectName()))
			#print("job {0} started".format(self.watershed.id))
			#print("PartNr={0} \t NonOptPredCount={1} \t NonOptSuccCount={2}".format(self.watershed.PartNr,self.watershed.NonOptPredCount,self.watershed.NonOptSuccCount))
		FNULL = open(os.devnull, 'w')
		try:
			rc = self.watershed.CalculateBySWAT(PrepareInlets=True,MaxExeTime=3600, stdout=FNULL, stderr=sys.stderr)
			#LogFile.WriteScreen("Return code watershed:"+self.watershed.ProjectName()+" "+str(rc))
			#time.clock()-self.StartTime
		except:
			FNULL.close()
			with optimization_rlock:
				self.watershed.isCalculated=False
				print(("Error calculating  watershed:"+self.watershed.ProjectName()))
		else:
			FNULL.close()
			with optimization_rlock:
				self.watershed.isCalculated=True
				print(("Finished calculation of watershed:"+self.watershed.ProjectName()))

