#winpython 3.8 https://winpython.github.io/
import os
import numpy as np
import rasterio
from osgeo import ogr, osr,gdal
from rasterio.windows import Window
import pandas as pnd
import geopandas as gpnd
from rasterio import features
from rasterio.transform import Affine
import numba
from numba import jit,njit,from_dtype
from numba.core import types
from numba.typed import Dict
import datetime

import settings
import PG_helper
import GDAL_helper


bsize = 256
bsize2 = bsize*2

wd = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\expand"+"\\"
wd = r"c:\Calculations\deliniation"+"\\"
#resHDF = wd+"z_res.h5"
raster_iDEM0 = wd+"init\z_iDEM.tif"
raster_iDEM0 = wd+"init\z_test_idem.tif"
raster_id0= wd+"init\z_id.tif"
raster_id= wd+"z_id.tif"
raster_mask = wd+"z_mask.tif"
raster_dist = wd+"z_dist.tif"
raster_slope = wd+"z_slope.tif"
raster_dir= wd+"z_dir.tif"
raster_test= wd+"z_test.tif"

def TestTestTest():
	bw = []
	with rasterio.open(raster_iDEM0,"r") as d_raster:
		for b in d_raster.block_windows(1):
			bw.append(b)
	xbmax,ybmax = 0,0
	for b in bw:
		ybmax,xbmax = max(ybmax,b[0][0]),max(xbmax,b[0][1])
	wnds = np.empty( (ybmax+1,xbmax+1,2), dtype=object)
	for iyix,w in bw:
		wnds[iyix[0],iyix[1],0] = w # Window(w.col_off, w.row_off, w.width, w.height)
		wnds[iyix[0],iyix[1],1] = np.array([[w.row_off, w.col_off],[w.row_off+w.height, w.col_off+w.width],[w.height, w.width]],dtype=np.int32)
	res = np.zeros((bsize,bsize),dtype=np.int16)
	with rasterio.open(raster_test,"r+") as test_raster:
		for y,row in enumerate(wnds):
			for x,cell in enumerate(row):
				w = cell[0]
				ww = cell[1]
				res[:,:128] = y
				res[:,128:] = x
				test_raster.write(res[:ww[2][0],:ww[2][1]], window=w, indexes=1)
				if x==y:
					print(x)


def PrepareRasterMaskForDelin():
	# 0 remain the same
	# 1 updated
	# 2 - init ID
	# >3 no data
	with rasterio.open(raster_id0,"r") as id_raster:
		with rasterio.open(raster_iDEM0,"r") as idem_raster:
			with rasterio.open(raster_mask,"r+") as mask_raster:
				for ij,w in id_raster.block_windows(1):
					iddata = id_raster.read(1, window=w)
					idemdatar = idem_raster.read(1, window=w)
					m = (iddata>0).astype(np.uint8)
					m1 = (idemdatar<1).astype(np.uint8)
					mask_raster.write(2*m+4*m1, window=w, indexes=1)
					if ij[0] == ij[1]:
						print(ij[0])

def createRastersForDelin(createIDEM=True):
	#demRastr = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Data\DEM\CombinedDEMs\dem_5m\hdr.adf"
	demRastr = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\DEM_5m_lakes.tif"
	edgesShape = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\1_noPetera\Edges.shp"
	if createIDEM:
		GDAL_helper.copy2GTiffRaster(demRastr,raster_iDEM0,gdal.GDT_Int16,settings.CoordSyst.LKS94_Lithuania_TM,-1,-1,COMPRESS=None)
		namedRasterBands={"a":demRastr}
		def numpyFunction(**namedArrays):
			return np.array((namedArrays["a"]+10)*100).astype(np.int16)
		GDAL_helper.rasterCalc(raster_iDEM0,numpyFunction, **namedRasterBands)

	GDAL_helper.copy2GTiffRaster(raster_iDEM0,raster_dist,gdal.GDT_Int16,settings.CoordSyst.LKS94_Lithuania_TM,0,-1,COMPRESS=None)
	GDAL_helper.copy2GTiffRaster(raster_iDEM0,raster_slope,gdal.GDT_Int16,settings.CoordSyst.LKS94_Lithuania_TM,0,-1,COMPRESS=None)
	GDAL_helper.copy2GTiffRaster(raster_iDEM0,raster_dir,gdal.GDT_Byte,settings.CoordSyst.LKS94_Lithuania_TM,0,255,COMPRESS=None)
	GDAL_helper.copy2GTiffRaster(raster_iDEM0,raster_mask,gdal.GDT_Byte,settings.CoordSyst.LKS94_Lithuania_TM,0,0,COMPRESS=None)

	raster_id_ds = GDAL_helper.copy2GTiffRaster(raster_iDEM0,raster_id0,gdal.GDT_Int16,settings.CoordSyst.LKS94_Lithuania_TM,0,0,COMPRESS=None)
	vec_ds = ogr.Open(edgesShape)
	lyr = vec_ds.GetLayer()
	gdal.RasterizeLayer(raster_id_ds, [1], lyr,None,None,[0], options=['ALL_TOUCHED=TRUE','ATTRIBUTE=OBJECTID'])
	vec_ds = None
	PrepareRasterMaskForDelin()
	
def testSpeed():
	import h5py
	raster_test= wd+"z_test.fif"
	bw = []
	with rasterio.open(raster_id,"r") as d_raster:
		for b in d_raster.block_windows(1):
			bw.append(b)
	xbmax,ybmax = 0,0
	bsize = 256
	for b in bw:
		ybmax,xbmax = max(ybmax,b[0][0]),max(xbmax,b[0][1])
	with rasterio.open(raster_id,"r") as d_raster:
		t0 = datetime.datetime.now()
		for ij,w in bw:
			darr = d_raster.read(1, window=w)
			m = darr>0
			if ij[0]==ij[1] and ij[0]%20==0:
				print(ij[0])
		print("read:{0}".format(datetime.datetime.now()-t0))
	with rasterio.open(raster_id,"r") as d_raster:
		with rasterio.open(raster_test,"r+") as test_raster:
			t0 = datetime.datetime.now()
			for ij,w in bw:
				darr = d_raster.read(1, window=w)
				m = darr>0
				if ij[0]==ij[1] and ij[0]%20==0:
					print(ij[0])
				test_raster.write(m.astype(np.int16), window=w, indexes=1)
		print("read+write:{0}".format(datetime.datetime.now()-t0))

#def createArraysForDelin():
#	import h5py
#	wd = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\expand"+"\\"
#	resHDF = wd+"z_res.h5"
#	raster_iDEM = wd+"init\z_iDEM.fif"
#	raster_mask = wd+"z_mask.fif"
#	raster_dist = wd+"z_dist.fif"
#	raster_slope = wd+"z_slope.fif"
#	raster_id= wd+"init\z_id.fif"
#	raster_dir= wd+"z_dir.fif"
#	bw = []
#	with rasterio.open(raster_id,"r") as d_raster:
#		for b in d_raster.block_windows(1):
#			bw.append(b)
#	xbmax,ybmax = 0,0
#	bsize = 256
#	for b in bw:
#		ybmax,xbmax = max(ybmax,b[0][0]),max(xbmax,b[0][1])
#	hdf5_res = h5py.File(resHDF, "w")
#	try:
#		dshape = (ybmax*bsize,xbmax*bsize)
#		chunks=(bsize,bsize)
#		#"lzf"
#		id_ds = hdf5_res.require_dataset("id", dshape,chunks=chunks, 
#											compression=None,shuffle=False,dtype=np.int16)
#		dist_ds = hdf5_res.require_dataset("dist", dshape,chunks=chunks, 
#											compression=None,shuffle=False,dtype=np.int16)
#		slope_ds = hdf5_res.require_dataset("slope", dshape,chunks=chunks, 
#											compression=None,shuffle=False,dtype=np.int16)
#		idem_ds = hdf5_res.require_dataset("idem", dshape,chunks=chunks, 
#											compression=None,shuffle=False,dtype=np.int16)
#		dir_ds = hdf5_res.require_dataset("dir", dshape,chunks=chunks, 
#											compression=None,shuffle=False,dtype=np.uint8)
#		mask_ds = hdf5_res.require_dataset("mask", dshape,chunks=chunks, 
#											compression=None,shuffle=False,dtype=np.uint8)
#		updated_ds = hdf5_res.create_dataset("updated",data=np.zeros((ybmax,xbmax),dtype=np.uint8),shuffle=False,dtype=np.uint8)
#		#dir_ds[:,:] = 0
#		#hdf5_res.flush()
#		#mask_ds[:,:] = 0
#		#hdf5_res.flush()
#		#slope_ds[:,:] = 0
#		#hdf5_res.flush()
#		#dist_ds[:,:] = -1
#		#hdf5_res.flush()
#		with rasterio.open(raster_id,"r") as d_raster:
#			t0 = datetime.datetime.now()
#			for ij,w in bw:
#				darr = d_raster.read(1, window=w)
#				id_ds[w.row_off:w.row_off+w.height,w.col_off:w.col_off+w.width]=darr
#				m = darr>0
#				dist_ds[w.row_off:w.row_off+w.height,w.col_off:w.col_off+w.width]=np.where(m,0,-1)
#				mask_ds[w.row_off:w.row_off+w.height,w.col_off:w.col_off+w.width]=np.where(m,1,0)
#				if ij[0]==ij[1]:
#					print(ij[0])
#			hdf5_res.flush()
#			print(datetime.datetime.now()-t0)

#		with rasterio.open(raster_iDEM,"r") as d_raster:
#			t0 = datetime.datetime.now()
#			for ij,w in bw:
#				darr = d_raster.read(1, window=w)
#				idem_ds[w.row_off:w.row_off+w.height,w.col_off:w.col_off+w.width]=darr
#				if ij[0]==ij[1]:
#					print(ij[0])
#			hdf5_res.flush()
#			print(datetime.datetime.now()-t0)
#		hdf5_res.flush()
#	finally:
#		hdf5_res.close()

def createArraysForDelin(rasterWindows):
	ybmax,xbmax,wo = rasterWindows.shape
	res = {}
	res["id"] = [raster_id,np.zeros((3*bsize,xbmax*bsize),np.int16),0]
	res["iDEM"] = [raster_iDEM0,np.zeros((3*bsize,xbmax*bsize),np.int16),0]
	res["dist"] = [raster_dist,np.zeros((3*bsize,xbmax*bsize),np.int16),0]
	res["slope"] = [raster_slope,np.zeros((3*bsize,xbmax*bsize),np.int16),0]
	res["dir"] = [raster_dir,np.zeros((3*bsize,xbmax*bsize),np.uint8),0]
	res["mask"] = [raster_mask,np.zeros((3*bsize,xbmax*bsize),np.uint8),0]
	return res;

def makeWindowsArray():
	bw = []
	with rasterio.open(raster_id0,"r") as d_raster:
		for b in d_raster.block_windows(1):
			bw.append(b)
	xbmax,ybmax = 0,0
	for b in bw:
		ybmax,xbmax = max(ybmax,b[0][0]),max(xbmax,b[0][1])
	wnds = np.empty( (ybmax+1,xbmax+1,2), dtype=object)
	for iyix,w in bw:
		wnds[iyix[0],iyix[1],0] = w # Window(w.col_off, w.row_off, w.width, w.height)
		wnds[iyix[0],iyix[1],1] = np.array([[w.row_off, w.col_off],[w.row_off+w.height, w.col_off+w.width],[w.height, w.width]],dtype=np.int32)
	return wnds

def shiftArrY(row3arr,initval=None):
	row3arr[:bsize,:] = row3arr[bsize:bsize2,:]
	row3arr[bsize:bsize2,:]=row3arr[bsize2:,:]
	if initval is not None:
		row3arr[bsize2:,:]=initval

def readBlocRow(rasterFile,row3arr,rasterWindows,iyBlock,row3BlocNr):
	with rasterio.open(rasterFile,"r") as rstr:
		#print(f"read file y:{iyBlock} from {rasterFile}")
		rcsh = rasterWindows.shape
		y0 = row3BlocNr*bsize
		for ix in range(rcsh[1]):
			w,ww = rasterWindows[iyBlock,ix]
			darr = rstr.read(1, window=w)
			#if np.sum(darr)>0:
			#	print(f"block ok h:{iyBlock},w:{ix},{rasterFile}")
			row3arr[y0:y0+ww[2,0],ww[0,1]:ww[1,1]]=darr

def writeBlocRow(rasterFile,row3arr,rasterWindows,iyBlock,row3BlocNr):
	#print(f"write {rasterFile}=>{iyBlock},{row3BlocNr}")
	y0 = row3BlocNr*bsize
	with rasterio.open(rasterFile,"r+") as raster:
		rcsh = rasterWindows.shape
		for ix in range(rcsh[1]):
			w,ww = rasterWindows[iyBlock,ix]
			darr = row3arr[y0:y0+ww[2,0],ww[0,1]:ww[1,1]]
			raster.write(darr, window=w, indexes=1)


#[numba.int32(numba.int16,numba.int16,numba.int16,numba.int16,numba.int16,numba.uint8,numba.int16,numba.int16,numba.int16,numba.int16,numba.int16[:,:], numba.int16[:,:],numba.int16[:,:],numba.int16[:,:],numba.uint8[:,:],numba.uint8[:,:])]
@jit([numba.int32(numba.int16,numba.int16,numba.int16,numba.int16,numba.int16,numba.int16,numba.uint8,numba.int16,numba.int16,numba.int16,numba.int16,numba.int16[:,:], numba.int16[:,:],numba.int16[:,:],numba.int16[:,:],numba.uint8[:,:],numba.uint8[:,:])],nopython=True)
def fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar):
	res = 0
	iy1,ix1 = iy+dy,ix+dx
	m = mask_ar[iy1,ix1]
	if m<4 and (not m==2):
		z1 = idem_ar[iy1,ix1]
		if z1>=z:
			slope=slope_ar[iy1,ix1]
			sl1 = (z1-z)*idd
			if sl1>slope:
				dir_ar[iy1,ix1]=dir
				dist_ar[iy1,ix1] = dist1
				mask_ar[iy1,ix1] = 1
				id_ar[iy1,ix1] = id
				slope_ar[iy1,ix1] = sl1
				res = 1
			elif sl1==slope:
				d1 = dist_ar[iy1,ix1]
				if d1>dist1:
					dir_ar[iy1,ix1]=dir
					dist_ar[iy1,ix1] = dist1
					mask_ar[iy1,ix1] = 1
					id_ar[iy1,ix1] = id
					res = 1
				elif d1==dist1:
					if id_ar[iy1,ix1]<1:
						id_ar[iy1,ix1] = id
						res = 1
		mask_ar[iy1,ix1] = 0
	return res


@jit([numba.int32(numba.int32,numba.int16[:,:], numba.int16[:,:],numba.int16[:,:],numba.int16[:,:],numba.uint8[:,:],numba.uint8[:,:])],nopython=True)
def fillCatchmArrays(ietations,id_ar, idem_ar, dist_ar, slope_ar, dir_ar,mask_ar):
	#id_ar = data["id"][1]
	#idem_ar = data["iDEM"][1]
	#dist_ar = data["dist"][1]
	#slope_ar = data["slope"][1]
	#dir_ar = data["dir"][1]
	#mask_ar = data["mask"][1]
	y,x = id_ar.shape
	for iter in range(ietations):
		res = 0
		if np.sum(id_ar)<1:
			return 0
		for iy in range(1,y-1):
			for ix in range(1,x-1):
				id = id_ar[iy,ix]
				if mask_ar[iy,ix]<4 and id>0:
					z = idem_ar[iy,ix]
					dist = dist_ar[iy,ix]
					dd =14
					idd=10
					dist1 = dist+dd
					#================================
					dir,dx,dy=4,0,1
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
					dir,dx,dy = 6,1,0
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
					dir,dx,dy = 0,0,-1
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
					dir,dx,dy = 2,-1,0
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r

					dd =10
					idd=14
					dist1 = dist+dd
					#================================
					dir,dx,dy = 5,1,1
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
					dir,dx,dy = 7,1,-1
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
					dir,dx,dy = 1,-1,-1
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
					dir,dx,dy = 3,-1,1
					r = fillNeighbours(z,dist,dd,idd,id,dist1,dir,iy,ix,dx,dy,id_ar,idem_ar,dist_ar,slope_ar,dir_ar,mask_ar)
					res = res | r
		if res==0:
			break
	return res

def readDATABlocRow(data,rasterWindows,iyBlock,row3BlocNr):
	for k,v in data.items():
		fn,row3Array,initVal = v[0],v[1],v[2]
		readBlocRow(fn,row3Array,rasterWindows,iyBlock,row3BlocNr)

def writeDATABlocRow(data,rasterWindows,iyBlock,row3BlocNr):
	for k,v in data.items():
		if k=="iDEM":
			continue
		fn,row3Array,initVal = v[0],v[1],v[2]
		writeBlocRow(fn,row3Array,rasterWindows,iyBlock,row3BlocNr)

def shiftDATAArrY(data):
	for k,v in data.items():
		fn,row3Array,initVal = v[0],v[1],v[2]
		shiftArrY(row3Array,initval=initVal)

def StartDeliniation():
	rasterWindows = makeWindowsArray()
	data = createArraysForDelin(rasterWindows)
	ybmax,xbmax,wo = rasterWindows.shape
	#read only 3 rows of cells
	# y-1,y,y+1
	print("start")
	id_ar = data["id"][1]
	idem_ar = data["iDEM"][1]
	dist_ar = data["dist"][1]
	slope_ar = data["slope"][1]
	dir_ar = data["dir"][1]
	mask_ar = data["mask"][1]
	ierations = 200
	ch=0
	t0 = datetime.datetime.now()
	#st = ybmax//10
	for iteration in range(1):
		readDATABlocRow(data,rasterWindows,0,1)
		readDATABlocRow(data,rasterWindows,1,2)
		for y in range(1,ybmax-1):
			shiftDATAArrY(data)
			readDATABlocRow(data,rasterWindows,y+1,2)
			ch = fillCatchmArrays(ierations, id_ar, idem_ar, dist_ar, slope_ar, dir_ar,mask_ar)
			if ch>0:
				writeDATABlocRow(data,rasterWindows,y-1,0)
			done = int(100*y/ybmax)
			if y%10==0:
				print("deliniation (it={0} - {1}%):{2}".format(iteration,done,datetime.datetime.now()-t0))
		if ch>0:
			writeDATABlocRow(data,rasterWindows,ybmax-2,1)
			writeDATABlocRow(data,rasterWindows,ybmax-1,2)


def hdfToRaster():
	wd = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\expand"+"\\"
	resHDF = wd+"z_res.h5"
	raster_iDEM = wd+"init\z_iDEM.fif"
	raster_mask = wd+"z_mask.fif"
	raster_dist = wd+"z_dist.fif"
	raster_slope = wd+"z_slope.fif"
	raster_id= wd+"z_id.fif"
	raster_dir= wd+"z_dir.fif"

	bw = []
	with rasterio.open(raster_id,"r") as d_raster:
		for b in d_raster.block_windows(1):
			bw.append(b)

	#updated = hdf5_res["updated"][:,:]
	hdf5_res = h5py.File(resHDF, "r")
	try:
		ds = hdf5_res["id"]
		with rasterio.open(raster_id,"r+") as raster:
			for ij,w in bw:
				darr =ds[w.row_off:w.row_off+w.height,w.col_off:w.col_off+w.width]
				raster.write(res, window=window, indexes=1)
		ds = hdf5_res["dir"]
		with rasterio.open(raster_dir,"r+") as raster:
			for ij,w in bw:
				darr =ds[w.row_off:w.row_off+w.height,w.col_off:w.col_off+w.width]
				raster.write(res, window=window, indexes=1)
	finally:
		hdf5_res.close()

def createRasterVIMSII(dir = r"r:\vimsii" +"\\", raster = r"r:\vimsii\deliniation.tif"):
	datafile = r"r:\vimsii\0_0_12531_14931"
	PG_helper.copy2GTiffRaster(r"r:\vimsii\viimsi.tif",raster,gdal.GDT_Int16,3301,-1,-1)
	dx,dy=12531,14931
	rd = np.fromfile(datafile,np.int16).reshape(dy,dx)
	#rd = np.fromfile(r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm_76320_x_58510.dat",np.int16).reshape(58510,76320)
	with rasterio.open(raster,"r+") as rstr:
		data_raster = None
		block_windows = rstr.block_windows(1)
		for ji, window in block_windows:
			d = rd[window.row_off:window.row_off+window.height,window.col_off:window.col_off+window.width]
			rstr.write(d, window=window, indexes=1)

def createRasterLT(dir = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg" +"\\",
				   raster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm.tif"):
	#datafile = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm_76320_x_58510.dat"
	#if not os.path.exists(raster):
	#	GDAL_helper.copy2GTiffRaster(settings.SlopeFile,raster,gdal.GDT_Int16,settings.CoordSyst.LKS94_Lithuania_TM,-1,-1)
	GDAL_helper.copy2GTiffRaster(settings.SlopeFile,raster,gdal.GDT_Int16,settings.CoordSyst.LKS94_Lithuania_TM,-1,-1)
	dx,dy=46000,45300
	fp = np.array([[0,0],[23000,0],[30320,0],[0,13210],[23000,13210]])
	x0,x1 = 26500,57500
	y0 = 29000
	x0,x1 = 40000,60000
	y0 = 40500
	fp1 = np.array([[[0,x0],[0,y0]],
				[[x0,x1],[0,y0]],
				[[x1,76320],[0,y0]],
				[[0,x0],[y0,58510]],
				[[x0,69000],[y0,58510]]])
	parts = ["0_0_46000_45300","23000_0_46000_45300","30320_0_46000_45300","0_13210_46000_45300","23000_13210_46000_45300"]
	rd = np.empty(shape=(58510,76320),dtype=np.int16)
	rd.fill(-1)
	if True:
		for i,fn in enumerate(parts):
			gpos = fp1[i]
			xx =gpos[0] - fp[i][0]
			yy =gpos[1] - fp[i][1]
			#if fn in ['23000_13210_46000_45300']:#'23000_0_46000_45300',
			#	d = np.fromfile(dir + fn,np.int16).reshape(dy,dx)
			#	d =d[yy[0]:yy[1],xx[0]:xx[1]]
			#else:
			#	d= -1
			d = np.fromfile(dir + fn,np.int16).reshape(dy,dx)
			d =d[yy[0]:yy[1],xx[0]:xx[1]]
			rd[gpos[1][0]:gpos[1][1],gpos[0][0]:gpos[0][1]] = d
			print(i)
	else:
		d = np.fromfile(r'c:\Calculations\deliniation\Test_raster\59870_17740_4000_4000',dtype=np.int16).reshape(4000,4000)
		rd[17740:17740+4000,59870:59870+4000] = d
	#rd = np.fromfile(r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm_76320_x_58510.dat",np.int16).reshape(58510,76320)
	with rasterio.open(raster,"r+") as rstr:
		data_raster = None
		block_windows = rstr.block_windows(1)
		for ji, window in block_windows:
			d = rd[window.row_off:window.row_off+window.height,window.col_off:window.col_off+window.width]
			rstr.write(d, window=window, indexes=1)


def extractFeatures(raster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm.tif",
					resultFile=r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\shapeFile\features.shp",
					tableName="delineation"):
	#datafile = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm_76320_x_58510.dat"
	i=0
	geoms = []
	tot_gdf = None
	if resultFile is None:
		engine=settings.pg_engine()
		PG_helper.DropTable(tableName,None,engine)
	with rasterio.open(raster,"r") as src:
		transf = src.transform
		block_windows = src.block_windows(1)
		for ji, window in block_windows:
			ar = src.read(1, window=window)
			m = ar>-1
			if np.any(m):
				geoms = []
				transform = transf*Affine.translation(window.col_off,window.row_off)
				for s, nr in features.shapes(ar, mask=m,transform=transform):
					geoms.append({'properties': {'id': int(nr)}, 'geometry': s})
				if len(geoms)>0:
					gdf = gpnd.GeoDataFrame.from_features(geoms,crs = src.crs)
					if resultFile is None:
						gdf.to_postgis(tableName,engine,schema=None,if_exists='append')
					else:
						tot_gdf = gdf if tot_gdf is None else tot_gdf.append(gdf)
					if (ji[0]==ji[1]):
						print(len(geoms),ji[0],ji[1])
			#geoms = [{'properties': {'id': nr}, 'geometry': s} for s, nr in shapes]
			#i+=1
			#if i>1000:
			#    break
	if tot_gdf is not None:
		tot_gdf.to_file(resultFile)
	else:
		#	#tot_gdf.to_postgis("delineation",engine,schema="catchmentData",if_exists='append')
		SQLtxt = """DROP TABLE IF EXISTS {TBL}_id;
		CREATE TABLE {TBL}_id as SELECT id, ST_Union(geometry) as shape FROM {TBL} GROUP BY id;""".format(TBL=tableName)
		PG_helper.executeSQL(SQLtxt,engine)
	return tot_gdf

def MakeLakesRaster():
	shapeTable="lakes"
	resShapeTable="kadastroid_shape"
	LakeRaster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\lakes.tif"
	raster_ID_field = "raster_id"
	PG_helper.createShapeTable4Rasterization(
		result_raster_lookupTBL="lookup_kad_raster",
		result_shape_TBL=resShapeTable,
		raster_ID_Field=raster_ID_field,
		id_Field="kadastroid",
		shapeTBL_schema="delin",#settings.LandUse.TableShapes[0], 
		shapeTBL=shapeTable,#settings.LandUse.TableShapes[1], 
		geom_col="shape",res_geom_col="shape")

	print("Lakes:LakesRasterIdTable created")
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(settings.SlopeFile, LakeRaster,shapeDS, resShapeTable, raster_ID_field)
	PG_helper.DropTable(resShapeTable)
	print("Landuse raster prepared")

def MakeLakesDEMRaster():
	engine = settings.pg_engine()
	
	SQLtxt = """
	DROP TABLE IF EXISTS public.lakes;
	ALTER TABLE {resTBL} DROP COLUMN IF EXISTS minz;
	ALTER TABLE {resTBL} DROP COLUMN IF EXISTS raster_id;
	ALTER TABLE {resTBL} ADD COLUMN minz double precision;
	ALTER TABLE {resTBL} ADD COLUMN raster_id integer;
	WITH tbl1 AS (SELECT p1.*,p2.min 
		FROM delin.lookup_kad_raster as p1 LEFT OUTER JOIN delin.min_lakes as p2 ON (p1.raster_id=p2.raster_id))
	UPDATE {resTBL} SET (raster_id,minz) = (SELECT raster_id,min FROM tbl1 WHERE {resTBL}.kadastroid=tbl1.kadastroid);
	CREATE TABLE public.lakes as SELECT * FROM {resTBL};
	""".format(resTBL=PG_helper.getCompleteTableName(("delin","lakes")) )
	PG_helper.executeSQL(SQLtxt,engine)

	shapeTable="lakes"
	resShapeTable="kadastroid_shape"
	LakeRaster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\lakes_DEM.tif"
	raster_ID_field = "raster_id"
	shapeDS = settings.OGR_pgdataset()
	GDAL_helper.rasterizeShapesTemplateRaster(settings.SlopeFile, LakeRaster,shapeDS, "lakes", "minz",
								dataType=gdal.GDT_Float32,noDataValue=-10,constValue=-10)
	PG_helper.DropTable("lakes","public",engine)
	print("Lakes min value ok")

def MakeLakesMinDepth():
	settings.SlopeFile
	LakeRaster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\lakes.tif"
	demRastr = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Data\DEM\CombinedDEMs\dem_5m\hdr.adf"
	stat = GDAL_helper.rasterZonalStat(LakeRaster,demRastr,calcMean=True,calcStd=False)
	#del stat["count"]
	#del stat["std"]
	#del stat["max"]
	#del stat["mean"]
	#stat=pnd.DataFrame(stat,index=None)
	#stat.rename(columns = {"mean":"slope"}, inplace = True)
	engine = settings.pg_engine()
	PG_helper.DropTable("min_lakes","delin",engine)
	stat.to_sql("{0}".format("min_lakes"),con=engine,schema='{0}'.format("delin"),index=False )
	engine=None

def burnLakesMinDepth():
	outRaster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\DEM_5m_lakes.tif"
	LakeRaster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\deliniation\lakes_DEM.tif"
	demRastr = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Data\DEM\CombinedDEMs\dem_5m\hdr.adf"
	with rasterio.open(demRastr,"r") as dem:
		dem_nodataVal = np.array(dem.nodatavals)[0]
	with rasterio.open(outRaster, 'r+') as dst:
		nodataVal = -10.0
		with rasterio.open(demRastr,"r") as dem:
			with rasterio.open(LakeRaster,"r") as lakes:
				for ji, window in dst.block_windows(1):
					ar1 = dem.read(1, window=window)
					ar2 = lakes.read(1, window=window)
					m1 = ar1 == dem_nodataVal
					m2 = ~(ar2 == nodataVal)
					ar1[m1] = nodataVal
					ar1[m2] = ar2[m2]
					dst.write(ar1, window=window, indexes=1)#.reshape(window.height,window.width)

def make_DEM_Lakes():
	MakeLakesRaster()
	MakeLakesMinDepth()
	MakeLakesDEMRaster()
	burnLakesMinDepth()

def makeDeliniationPolygons(
	resultshp = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\shapeFile\features.shp",
	resultdisshp = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\shapeFile\features_dis.shp",
	resultraster=r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\catchm.tif"):
	
	###merge rasters
	#createRasterLT(dir = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg" +"\\",raster = resultraster)
	###extract shapes. if resultFile is none, then otput to postgreSql db LTSWAT public.tableName
	#catchm = extractFeatures(raster = resultraster,	resultFile=resultshp,tableName="delineation")

	## butu velams dissolve
	#catchm = gpnd.read_file(resultshp)
	print("start dissolve")
	catchm = catchm.dissolve(by='id')
	catchm.to_file(resultdisshp)
	print("Ok")

def dissolve(inshp = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\shapeFile\features.shp",
	outshp = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\shapeFile\features_dis.shp",disolveby="id"):
	catchm = gpnd.read_file(inshp)
	print("start dissolve")
	catchm = catchm.dissolve(by=disolveby)
	catchm.to_file(outshp)
	print("dissolve Ok")


def makeDeliniation_DEM_lakes():
	createRasterLT(dir = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg_J" + "\\",
					raster = r"s:\Calculations\\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg_J\catchm_rasterid_nolakes.tif")
	#extractFeatures(tableName="delineation_demlakes",
	#				#resultFile=None,
	#				resultFile=r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg_J\features.shp",
	#				raster = r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg_J\catchm_DEMLAKES_v1.tif")


def remap_DEM(shapeFileName=r"s:\Calculations\deliniation\delin.15.03.2021\delin_input_20210315_nolakes.shp",
				inRasterFile=r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg_J\catchm_rasterid.tif",
				outRasterFile=r"s:\Calculations\SWAT\PAIC_SWAT_plus\Setup\Catchments\5m\binapg_J\catchm_edgeid.tif"):
	import geopandas
	import fiona
	#GDAL_helper.copy2GTiffRaster(inRasterFile,raster,outRasterFile,settings.CoordSyst.LKS94_Lithuania_TM,-1,-1)
	shapefile = geopandas.read_file(shapeFileName)
	lookupRasterID=np.array(shapefile["rasterid"]).astype(np.int16)
	lookupResultVal=np.array(shapefile["id"]).astype(np.int32)
	#lookupRasterID = np.hstack((lookupRasterID,[0,-1,-2,-3]))
	#lookupResultVal = np.hstack((lookupResultVal,[0,-1,-2,-3]))
	GDAL_helper.rasterLookup(outRasterFile, inRasterFile,lookupRasterID,lookupResultVal,noDatValDest=-1)
	print("remap_DEM OK")
