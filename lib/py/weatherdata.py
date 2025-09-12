import pandas as pd
import numpy as np
import settings
import os,sys
import datetime
sys.path.append(settings.swatplus_editor_source+"\\api\\")
from helpers import utils
from database.project.climate import Weather_file
weather_types_PAIC={
    'Prec':'pcp',
    'T':'tmp',
    'RHUM':'hmd',
    'W10':'wnd',
    'Solar':'slr'
}
weather_type_defs = {
    'pcp': ['Prec'],
    'tmp': ['Tmax', 'Tmin'],
    'hmd': ['RHUM'],
    'wnd': ['W10'],
    'slr': ['Solar']
}


def write_station(station, df_station_data, basefilename, weather_type):
    dest_file = os.path.splitext(basefilename)[0] + f".{weather_type}"
    wtlist = weather_type_defs[weather_type]
    df = df_station_data[wtlist]
    print('Writing file:', dest_file)
    with open(dest_file, 'w+') as new_file:
        new_file.write(
            "{file}: {desc} data - file written by PAICSWAT+ script {today}\n".format(file=os.path.split(dest_file)[0],
                                                                                      desc=weather_type,
                                                                                      today=datetime.datetime.now()))
        new_file.write("nbyr".rjust(4))
        new_file.write("tstep".rjust(10))
        new_file.write("lat".rjust(10))
        new_file.write("lon".rjust(10))
        new_file.write("elev".rjust(10))
        new_file.write("\n")

        nbyr = df_station_data.index.year[-1] - df_station_data.index.year[0]+1

        new_file.write(str(nbyr).rjust(4))
        new_file.write("0".rjust(10))
        new_file.write("{0:.3f}".format(station.latitude).rjust(10))
        new_file.write("{0:.3f}".format(station.longitude).rjust(10))
        new_file.write("{0:.3f}".format(0).rjust(10))
        new_file.write("\n")
        for r in df.itertuples(index=True):
            d = r[0]
            new_file.write(str(d.year))
            new_file.write(str(d.dayofyear).rjust(5))
            new_file.write(' ')
            r=r._asdict()
            for wt in wtlist:
                utils.write_num(new_file, float(r[wt]), default_pad=10)
            new_file.write("\n")
def write_weather(project_weather_data,setupDir, weather_type, station_nums):
    dest_file=setupDir+'\\'+f"{weather_type}.cli"
    print('Preparing climate data for: ', weather_type)
    with open(dest_file, 'w+') as new_file:
        new_file.write("{file}.cli: {desc} file names - file written by PAICSWAT+ script {today}\n".format(file=weather_type, desc=weather_type, today=datetime.datetime.now()))
        new_file.write("filename\n")
        new_file_names = []
        for id in station_nums:
            station = project_weather_data.stations[id]

            df_station_data=pd.DataFrame(project_weather_data.stations[id].observations).T
            df_station_data=df_station_data.fillna(-99.0).resample('1D').asfreq(-99.0)
            new_file_name = f"{weather_type}{id}.{weather_type}"
            new_file_names.append(new_file_name)
            write_station(station,df_station_data,
              setupDir+'\\'+new_file_name,weather_type)
            Weather_file.create(
                filename=new_file_name,
                type=weather_type,
                lat=station.latitude,
                lon=station.longitude
            )
        # stations must be sorted by name otherwise SWAT+ could not found some stations
        for fn in sorted(new_file_names, key=str.lower):
            new_file.write(fn)
            new_file.write("\n")

def write_precipitation(project_weather_data,setupDir,  precipitation_nums):
    weather_type='pcp'
    dest_file=setupDir+'\\'+f"{weather_type}.cli"
    print('Preparing climate data for: ', weather_type)
    with open(dest_file, 'w+') as new_file:
        new_file.write("{file}.cli: {desc} file names - file written by PAICSWAT+ script {today}\n".format(file=weather_type, desc=weather_type, today=datetime.datetime.now()))
        new_file.write("filename\n")
        new_file_names = []
        wstids = np.unique([id for id, _, _ in precipitation_nums])
        wdata={}
        for id in wstids:
            station = project_weather_data.stations[id]
            #TODO next line is slow, must refactor code to store weather data in pandas table
            df_station_data=pd.DataFrame(project_weather_data.stations[id].observations).T
            df_station_data=df_station_data.fillna(-99.0).resample('1D').asfreq(-99.0)
            df_station_data=df_station_data[['Prec']]
            wdata[id]=df_station_data

        for id, cid, reldiff in precipitation_nums:
            df_station_data=wdata[id]
            if cid != None and reldiff != None:
                # precipitation correction for mean
                df_station_data=df_station_data*(1+reldiff)
                new_file_name = f"{weather_type}{id}_{cid}.{weather_type}"
            else:
                new_file_name = f"{weather_type}{id}.{weather_type}"
            new_file_names.append(new_file_name)

            write_station(station,df_station_data,
              setupDir+'\\'+new_file_name,weather_type)
            Weather_file.create(
                filename=new_file_name,
                type=weather_type,
                lat=station.latitude,
                lon=station.longitude
            )

        for fn in sorted(new_file_names, key=str.lower):
            new_file.write(fn)
            new_file.write("\n")

