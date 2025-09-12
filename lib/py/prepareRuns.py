# -*- coding: utf-8 -*-
"""
Created on Fri Mar 21 18:28:14 2014
utils for preparation of SWAT runs
@author: Juris
"""
import os
import config
import mdbSetup
import settings
import initPAICSWAT

def prepareRunBatch(project, batdir, threadcount=4, paicswatini = settings.PAICSWAT_INI, watershednamelist = [] ):#,subdir=settings.defaultResSubDir+"/"+settings.defaultCaseSubDir):
	"""
	 prepares batch files in batdir for calculation of the whole SWAT setup system
 	 project: catchments.TProject object
	 batdir - directory where to place bat files
	 threadcount - number of parallel processes to run
	 paicwatini - location of paicswat.ini file
	"""
	subdir=settings.defaultResSubDir+"/"+settings.defaultCaseSubDir
	lev = 0
	c = 1
	projects=[]	
	while c>0:
		c=0
		print("LEVEL:",lev+1)
		projects.append([])
		for wsh in project.watersheds.values():
			if watershednamelist == [] or wsh.ProjectName() in watershednamelist:
#			print "WATERSHED:",wsh.id
				ll=[] ## list ll is for testing recursive dependencies
				if wsh.getHierarchyLevel(ll)==lev:
					projects[lev].append(wsh)
					c+=1
		lev+=1
	maxlev=lev-1

	for lev in range(maxlev):
		projects[lev].sort(key=lambda wsh: wsh.numberOfHRUs(),reverse=True)

	batch=[]
	for lev in range(maxlev):
		batch.append([])
		for thread in range(threadcount):
			batch[lev].append([])
		HRUbythread=[]
		for thread in range(threadcount):
			HRUbythread.append(0)
			
		for wsh in projects[lev]:
			thread=HRUbythread.index(min(HRUbythread))
			HRUbythread[thread]+=wsh.numberOfHRUs()
			batch[lev][thread].append(wsh)
		
#		thread=0		
#		for wsh in projects[lev]:
#			batch[lev][thread].append(wsh)
#			thread+=1
#			if thread==threadcount:
#				thread=0
	print("Level","Thread","Setup","HRU")	
	for lev in range(maxlev):
		for thread in range(threadcount):
			for wsh in batch[lev][thread]:
				print(lev+1,thread+1,wsh.ProjectName(),wsh.numberOfHRUs())
	
	batfiles={}
	for lev in range(maxlev):
		for thread in range(threadcount):
			l=[]
			l.append("set wdir=%~dp0")
			l.append("set swatExe={swatExe}".format(swatExe=config.SWAT_EXE))
			for wsh in batch[lev][thread]:
				ms = mdbSetup.TmdbSetup(wsh)
#				l.append("copy /Y {swatExe} {setupswatdir}".format(swatExe=config.SWAT_EXE,setupswatdir=os.path.normpath(ms.SetupPath()+subdir)))
				l.append("cd %wdir%{setupDir}{subdir}".format(setupDir=ms.watershed.ProjectName()+"/",subdir=subdir))
				l.append("%swatExe%")
				l.append("cd %wdir%")
				del ms
			if len(l)>0:
				l.append("echo Done > t{0}.done".format(thread+1))
				l.append("exit")
				batfiles["run_l{0}_t{1}".format(lev+1,thread+1)]=l
	for bn,bf in batfiles.items():
		f=open(batdir+bn+".bat","w")			
		f.write("\n".join(bf))
		f.close()
	mainbat=[]
	mainbat.append("set inlets_exe={0}".format(config.UPDATEINLETS_EXE))
	mainbat.append("set paicswat_ini={0}".format(paicswatini))
	for lev in range(maxlev):
		for thread in range(threadcount):
			if len(batch[lev][thread])>0:
				mainbat.append("del /Q t{0}.done".format(thread+1))
		for thread in range(threadcount):
			if len(batch[lev][thread])>0:
				## > and & characters in dos bat should be escaped by ^ if used with start
				mainbat.append("start /b run_l{0}_t{1}.bat ^> run_l{0}_t{1}.log 2^>^&1".format(lev+1,thread+1))
		mainbat.append(":wait{0}".format(lev+1))
		mainbat.append("timeout /T 10 /NOBREAK")
		for thread in range(threadcount):
			if len(batch[lev][thread])>0:
				mainbat.append("IF NOT EXIST t{1}.done GOTO wait{0}".format(lev+1,thread+1))
		for thread in range(threadcount):
			if len(batch[lev][thread])>0:
				mainbat.append("del t{0}.done".format(thread+1))
		mainbat.append("echo Level {0} complete".format(lev+1))
		if lev<maxlev-1:
			mainbat.append("%inlets_exe% %paicswat_ini%")
	f=open(batdir+"all.bat","w")
	f.write("\n".join(mainbat))
	f.close()


