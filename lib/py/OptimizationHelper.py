import threading
import sys, os, shutil, time, datetime
import catchments
import SubBasinOptimisation
import mdbSetup
import settings
import calculation
import CalcHistory
import LogFile
import OptimizationSettings
import traceback
import ApplyMeasures
import SubBasinOptimisation
from CalcThreads import HardDrive_rlock, optimization_rlock


def PrepareProjectForOptimisation(project,restoreWatout=False):
	# prepare watrsheds for optimization
	# go trom upstrem level to downstream
	# fill CalcHistory field
	project.SetWatershedsDependencies()
	hl = calculation.getHierarchyLevels(project)
	for i in hl:
		for wsh in i:
			try:
				wsh.CalcHistory = CalcHistory.WatershedCalcHistory(wsh,restoreWatout)
				wsh.Skip = False
			except:
				#CalcHistory.WatershedFolders(wsh).ClearHistory()
				wsh.CalcHistory = CalcHistory.WatershedCalcHistory(wsh,restoreWatout)
			wsh.isCalculated = False
	# check is CalcHistory exists
	res = True
	for wsh in project.watersheds.values():
		if not hasattr(wsh, 'CalcHistory'):
			print(("Watershead {0} is not initialised!".format(wsh.ProjectName())))
			res = False
	return res


class OptimizationLoopSettings:
	def __init__(self, aThreadCount=1):
		self.ThreadCount = aThreadCount
		# MaxExecutionTimeForSWAT=600
		#MaxExecutionTimeForWatershedOptimisation=10800



class OptimizationThread(threading.Thread):
	def __init__(self, aWatershed, aCalcLoop):
		super(OptimizationThread, self).__init__()
		self.watershed = aWatershed
		self.CalcLoop = aCalcLoop
		# ThreadCount
		#MaxExecutionTimeForSWAT
		#MaxExecutionTimeForWatershedOptimisation

	def run(self):
		SubBasinOptimisation.GeneticOptimization(self.watershed)

class CalculateMeasureThread(threading.Thread):
	def __init__(self, aWatershed, aCalcLoop):
		super(CalculateMeasureThread, self).__init__()
		self.watershed = aWatershed
		self.CalcLoop = aCalcLoop
	def run(self):
		SubBasinOptimisation.CalculateMeasureSimple(self.watershed, self.CalcLoop.measure)

class CalculateAllMeasuresThread(threading.Thread):
	def __init__(self, aWatershed, aCalcLoop):
		super(CalculateAllMeasuresThread, self).__init__()
		self.watershed = aWatershed
		self.CalcLoop = aCalcLoop
	def run(self):
		SubBasinOptimisation.CalculateMeasures(self.watershed,False)
		with optimization_rlock:
			self.watershed.isCalculated = True

class WatershedBaselineCalcThread(threading.Thread):
	def __init__(self, aWatershed, aCalcLoop):
		super(WatershedBaselineCalcThread, self).__init__()
		self.watershed = aWatershed
		self.CalcLoop = aCalcLoop
		self.StartTime = time.clock()
		#self.watershed.CalcHistory.Summary.CurrentStatus="Baseline calculation:initialisation"

	def run(self):
		SubBasinOptimisation.CalculateBaseline(self.watershed, setAsCalculated=True)
		return None

class BestCalcThread(threading.Thread):
	def __init__(self, aWatershed, aCalcLoop):
		super(BestCalcThread, self).__init__()
		self.watershed = aWatershed
		self.CalcLoop = aCalcLoop
		self.StartTime = time.clock()
		#self.watershed.CalcHistory.Summary.CurrentStatus="Baseline calculation:initialisation"

	def run(self):
		SubBasinOptimisation.RestoreBestSWATProjectFromHistory(self.watershed)
		return None
