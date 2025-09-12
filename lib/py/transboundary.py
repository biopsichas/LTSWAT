# -*- coding: utf-8 -*-
"""
Created on Tue May 06 19:49:27 2014

@author: Juris
"""
import os,shutil,RunExe
import config, settings
import numpy as np
import pandas as pnd
import datetime

def updateTransboundaryInlets(self):
	"""
	 apply transboundaryInlets to one MDB setup
	 this is the method of mdbSetup.TmdbSetup	
	"""
	directory=self.SetupPath()+self.lastsubdir
	for cment in self.watershed.catchments:
		if len(cment.segment.externalinlets)>0:
			print("Applying transboundary inlets")
			for inl in cment.segment.externalinlets:
				if inl.id in settings.transBoundaryInlets:
					if (not os.path.exists(directory)) or (self.lastsubdir==""):
						print("WARNING no transboundary inflow applied for {0} because SWAT setup does not yet exist or is not actualised!".format(inl.name))
					else:
						print("Extracting time series for inlet:",inl.name)
						externalmodelfile=settings.transBoundaryInlets[inl.id]["External_WATOUT"]
						outfile=directory+"/"+"{0}t.dat".format(cment.localsubbasinnr)
						## checking whether transboundary data is copied from observations or from external(Belorussia) model
						if os.path.exists(externalmodelfile):
							## copying transboundary data from Belorussia model
							print("Copying model output file from :",externalmodelfile)
							shutil.copyfile(externalmodelfile,outfile)
						else:							
							## extracting and copying transboundary data from observation data
							qstation=settings.transBoundaryInlets[inl.id]["QStation"]
							wqstation=settings.transBoundaryInlets[inl.id]["WQStation"]
							print("Extracting time series from observations:",qstation,wqstation)
							param="\""+settings.Q_DATA+"\" \""+settings.WQ_DATA+"\" " +"{0} {1} {2}0101 {3}0101".format(qstation,wqstation,settings.SimulationPeriod["IYR"],settings.SimulationPeriod["IYR"]+settings.SimulationPeriod["NBYR"]) + " \""+outfile+"\""
							RunExe.RunUtil(ExePath=config.ExtractObservedLoads_EXE, parameters=param,MaxExeTime=3600)

def ExtractObservedLoads(QobsFileName, WqObsFileName, QstatNr, WQStatNr, StartDate, EndDate, outFileName):
	def readStationData(fileName, stationID, parse_dates="DATE"):
		file_str, ext = os.path.splitext(fileName)
		#stations = pnd.read_csv(file_str+r".sta", sep='\t',header=0)
		#stations = stations[stations[stations.columns[0]]==stationID]
		#del stations[stations.columns[0]]
		st_data = pnd.read_csv(file_str+r".txt",  na_values=["-"], sep='\t',skiprows=[1],header=0, parse_dates=[parse_dates], date_parser=lambda x: datetime.datetime.strptime(x, "%Y.%m.%d"))
		intcol = set(["STAT","Station","StationID"])
		floatcol = set(["T","Tmin","Tmax","Prec","W10","RHUM","Solar","Flow", "SS", "DO", "BOD7", "NH4-N","NO2-N", "NO3-N", "N mineral", "N total","PO4-P", "P total", "N-Org", "P-Org"])
		cols = set(st_data.columns)
		for cn in cols.intersection(intcol):
			st_data[cn]=pnd.to_numeric(st_data[cn],errors='coerce', downcast="integer")
		for cn in cols.intersection(floatcol):
			st_data[cn]=pnd.to_numeric(st_data[cn],errors='coerce', downcast="float")
		st_data = st_data[st_data[st_data.columns[0]]==stationID]
		st_data.index = st_data[parse_dates]
		st_data=st_data.sort_index()
		del st_data[st_data.columns[0]]
		del st_data[parse_dates]
		#st_data = st_data.pivot(index=st_data.columns[1], columns=st_data.columns[0], values=st_data.columns[2:])
		return st_data.interpolate()
	Q = readStationData(QobsFileName,QstatNr,"DATE")
	WQ = readStationData(WqObsFileName,WQStatNr,"Date")
	dtrange = pnd.date_range(start=StartDate, end=EndDate)
	qwd = list(WQ.columns)
	qwd = dict(zip(qwd,np.arange(len(qwd))))
	Q=np.array(Q.reindex(dtrange.values).interpolate()).flatten()
	WQ = np.array(WQ.reindex(dtrange.values).interpolate()).transpose()
	#'StationID', 'Date', 
	#'Flow', 'SS', 'DO', 'BOD7', 'NH4-N', 'NO2-N', 'NO3-N', 'N mineral', 'N total', 'PO4-P', 'P total', 'N-Org', 'P-Org'
	varcoeff = np.array([86400.0,86.4*1e-3,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,86.4,],dtype=np.float)
	WQ = WQ*varcoeff[:WQ.shape[0],np.newaxis]*Q[np.newaxis,:]
	WQ[0,:] = Q*varcoeff[0]
	WQ = np.nan_to_num(WQ)
	restbl = pnd.DataFrame(index = dtrange)
	restbl["jday"] = dtrange.dayofyear
	restbl["mo"] = dtrange.month
	restbl["day_mo"] = dtrange.day
	restbl["yr"] = dtrange.year
	restbl["name"] = "ch1"
	restbl["type"] = "ds"
	for cn in ["flo","sed","orgn","sedp","no3","solp","chla","nh3","no2","cbod","dox","san","sil","cla","sag","lag","grv","null"]:
		restbl[cn] = 0.0
	restbl["flo"] = WQ[qwd["Flow"]]
	restbl["sed"] = WQ[qwd["SS"]]
	restbl["dox"] = WQ[qwd["DO"]]
	restbl["cbod"] = WQ[qwd["BOD7"]]
	restbl["nh3"] = WQ[qwd["NH4-N"]]
	restbl["no2"] = WQ[qwd["NO2-N"]]
	restbl["no3"] = WQ[qwd["NO3-N"]]
	restbl["solp"] = WQ[qwd["PO4-P"]]
	restbl["orgn"] = WQ[qwd["N-Org"]]
	restbl["sedp"] = WQ[qwd["P-Org"]]
	restbl.to_csv(outFileName, sep=" ", index=False, header=True,float_format='%.7g')