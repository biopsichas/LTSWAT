import os,csv,datetime,copy
from common import strtofloatdef,strtointdef,strtodatedef
import tableofcolumn
## class for storing observation data 
weatherdatatypes=['T','Prec','W10','RHUM','Solar']
class TObservationData:
	def __init__(self):
		self.columns = {}
		self.stations = {}
	def export_table(self, station_id_list=None, column_list=None, startdate=None, enddate=None):
		"""
		method exports data as tableofcolumn.TTable object
		station station_id_list is list of station ids to export (None exports all stations)
		column_list is columns to export (None exports all columns), datetime is always exported
		"""
		table = tableofcolumn.TTable()
		table.addColumn(datatype=datetime, name="Date")
		datelist = []
## prepare  date list		
		for staid, sta in self.stations.items():
			if station_id_list == None or staid in station_id_list:
				for dt in sta.observations:
					datelist.append(dt)
## prepare date column		
		dtlist = {}
		for dt in sorted(datelist):
			if (startdate == None or dt>=startdate) and (enddate == None or dt<=enddate):
				dtindex = dtlist.get(dt)
				if dtindex == None:
					table.addRowDict(Date=dt)
					dtindex = table.rowCount() - 1
					dtlist[dt] = dtindex
## fill other values			
		for staid, sta in self.stations.items():
			if station_id_list == None or staid in station_id_list:
				for dt, data in sta.observations.items():
					if (startdate == None or dt>=startdate) and (enddate == None or dt<=enddate):
						dtindex = dtlist.get(dt)
						if dtindex != None:
							for ctype in self.columns:
								if column_list == None or ctype in column_list:
									columnname = (staid, ctype)
									col = table.getCol(columnname)
									if col == None:
										table.addColumn(datatype=float, name=columnname)
									table.replaceRowDict(dtindex, {columnname:data[ctype]})				
		return table
## method reads observation data from file
	def ReadFromFile(self, filename):
## reading stations from file with extension .sta		
		print("Reading stations from ",os.path.splitext(filename)[0]+'.sta')
		self.ReadStations(os.path.splitext(filename)[0]+'.sta')
## reading observation datas from file with extension .txt
		print("Reading data from ",os.path.splitext(filename)[0]+'.txt')
		self.ReadData(os.path.splitext(filename)[0]+'.txt')
## method reads stations  from tab delimited text file 
	def ReadStations(self, filename):
		self.stations = {}
		in_file = open(filename,"r", encoding="utf8")# "rb")
		reader=csv.reader(in_file,delimiter='\t')
		header = [h.upper() for h in next(reader, None)]  # skip the header
		areapos = header.index("AREA") if "AREA" in header else -1 ## find position of area (if any)
		for line in reader:
			sta = TStationData()
			sta.id = int(line[0]) ## column 0 - stationID
			sta.name = line[1]    ## column 1 - station name
			sta.x = float(line[2]) ## column 2 - station x coordinate
			sta.y = float(line[3]) ## column 3 - station y coordinate
			if areapos >= 0:
				sta.area = strtofloatdef(line[areapos]) ## assign station area
			sta.observations = {}
			self.stations[sta.id] = sta
		in_file.close()
	def ReadData(self, filename):
		for sta in self.stations.values():
			sta.observations={}
		in_file = open(filename, "r") #"rb"
		reader=csv.reader(in_file,delimiter='\t')
		header=next(reader)
		self.columns=header[2:] ## 0th column stationID, 1st column date (yyyy.mm.dd)
		header=next(reader)
		try:
			for line in reader:
				staid = strtointdef(line[0])
				if staid in list(self.stations.keys()):
					sta=self.stations[staid]
					dt = strtodatedef(line[1],'%Y.%m.%d',None)
					if dt:
						sta.observations[dt]=dict(list(zip(self.columns,list(map(strtofloatdef,line[2:])))))
		except:
			print('Error reading observations:', line)
			raise
		in_file.close()
		return None
	def PrintStations(self):
		for sta in self.stations.values():
			sta.PrintStation()
	def PrintObservations(self):
		for sta in self.stations.values():
			for k in sorted(sta.observations.keys()):
				print(k,sta.observations[k])	
## class for storing one station data
class TStationData:
	def __init__(self):
		self.id = -1
		self.name = ""
		self.x = 0
		self.y = 0
		self.latitude = None
		self.longitude = None
		self.area  = None # station basin area in km^2 (optional)
		self.observations = {} 
	def PrintStation(self):
		print(('{sta.id},{sta.name},{sta.x},{sta.y}'.format(sta=self)))
	def countObs(self):
		result={}
		for kv in self.observations.values():
			for k,v in kv.items():
				if v:
					if k in list(result.keys()):					
						result[k]+=1
					else:
						result[k]=1
		return result
	def Copy(self):
		sta = TStationData()
		sta.id = self.id
		sta.name = self.name
		sta.x = self.x
		sta.y = self.y
		sta.area = self.area
		sta.observations = copy.deepcopy(self.observations)
		return sta
	def obsOpSum(self,source):
		for dt in source.observations:
## nodotaja varianta seit bija kluda nepieskatija sources datus, ja tada dt nebija selfaa, japarbauda ietekme								
			if dt not in self.observations:				
				self.observations[dt]={}			
			for k,v in source.observations[dt].items():
				if v!=None:
					if k not in self.observations[dt]:
						self.observations[dt][k] = None
					if self.observations[dt][k]!=None:
						self.observations[dt][k]+=v
					else:				
						self.observations[dt][k]=v
#od = TObservationData()
#od.ReadFromFile('u:/Grupas/AAA/Lietuva2014/Script/test/Data/Observations/weatherdata.txt')
#for st in od.stations.itervalues():
#	print st.id,st.countObs()
