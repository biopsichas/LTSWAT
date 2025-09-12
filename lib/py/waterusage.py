# -*- coding: utf-8 -*-
"""
Created on Tue Jun 10 18:17:07 2014
routines for application  of water usage
@author: Juris
"""
import settings
def updateWUS(self):
	"""
	this function of mdbsetup.Tmdbsetup applies water usage data for one watershed
	"""
	## water usage data in SWAT2012 is not allowed to change year by year, but just seasonally
	## we apply constant average value of water usage in each of 12 months
	print("Updating water usage")
	wateruse_column_name = "WaterUse"
	startyear = settings.SimulationPeriod["IYR"]
	yearcount = settings.SimulationPeriod["NBYR"]
	wuobs=self.watershed.project.waterusers
	for cment in self.watershed.catchments:		
#		print "WUS:",cment.id
		if len(cment.pointSources)>0:
			## prepare sum of water users in subbasin			
		    ## we assume that water users are at the same locations as PointSources
		    ## and use relation of pointsources to catchments in cment.pointSources
			sta=wuobs.stations[cment.pointSources[0]].Copy()
#			print "WUS_STA0:",wuobs.stations[cment.pointSources[0]].id
#			for k in sorted(wuobs.stations[cment.pointSources[0]].observations.iterkeys()):
#				print k,wuobs.stations[cment.pointSources[0]].observations[k]	
			
			for i in range(1,len(cment.pointSources)):
#				print "WUS_STA:",i,wuobs.stations[cment.pointSources[i]].id
#				for k in sorted(wuobs.stations[cment.pointSources[i]].observations.iterkeys()):
#					print k,wuobs.stations[cment.pointSources[i]].observations[k]	
#				print "--------------"
				sta.obsOpSum(wuobs.stations[cment.pointSources[i]])

#			print "TOTSTA:"
#			for k in sorted(sta.observations.iterkeys()):
#				print k,sta.observations[k]	
				
			## calculate average water usage in catchment
			wus_tot = 0.0
			wus_count = 0
			for dt,obs in sta.observations.items():
				yy = dt.year
#				print dt, yy
				if yy>=startyear and yy<=startyear+yearcount: ## do it only for years of simulation
					wus = obs.get(wateruse_column_name)
#					print dt, wus
					if wus != None:
						wus_tot += wus
						wus_count+=1
			if wus_count > 0:
				wus_tot/=wus_count
#			print "WUSTOT:",wus_tot	
			row = {}
			for m in range(1,13): ## for each of the months
				row["WURCH"+str(m)] = wus_tot / 1e4 ## conversion: WURCH variable in 10^4 m^3/day wus_tot in m^3/day
			self.RunUpdateSQL(tablename='wus',SUBBASIN=cment.localsubbasinnr,values=row,commit=False)
	self.MDBconnection.commit()		

