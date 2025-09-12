import os
import sys
import zipfile


class InletsArchive:
	def __init__(self, fileNameList):
		self.files = fileNameList
		if len(fileNameList)>0:
			self.workdir = os.path.dirname(fileNameList[0])
			self.baselineArchives = self.workdir+ "/BaselineInletArchive.zip"
			self.bestArchives = self.workdir+"/BestInletsArchive.zip"
		else:
			self.workdir = None		
			self.baselineArchives = None
			self.bestArchives = None
		

	def unpack(self, ArchivePath):
		if ArchivePath is None:
			return True
		res = False
		if os.path.exists(ArchivePath):
			archv = zipfile.ZipFile(ArchivePath, 'r', zipfile.ZIP_DEFLATED)
			print(("unpack inlets {0} ".format(self.workdir)))
			try:
				for fn in self.files:
					with open(fn, "w") as f:
						f.write(archv.read(os.path.split(fn)[1]))
			except:
				import traceback
				traceback.print_exc()
				errstr = "unpack inlets exception {0}!!!".format(self.workdir)
				print(errstr)
				raise NameError(errstr)
				res = False
			else:
				res = True
			finally:
				archv.close()
		return res

	def pack(self, ArchivePath):
		if ArchivePath is None:
			return True
		res = False
		archv = zipfile.ZipFile(ArchivePath, 'w', zipfile.ZIP_DEFLATED)
		print(("Pack inlets {0} ".format(self.workdir)))
		try:
			for fn in self.files:
				if os.path.exists(fn):
					archv.write(fn, os.path.split(fn)[1])
				else:
					res = False
					raise NameError("inlet file not exists {0}!!!".format(fn))
		except:
			import traceback
			traceback.print_exc()
			errstr = "pack inlets exception {0}!!!".format(self.workdir)
			print(errstr)
			raise NameError(errstr)
			res = False
		else:
			res = True
		finally:
			archv.close()
		return res

	def packBaseline(self):
		return self.pack(self.baselineArchives)

	def packBest(self):
		return self.pack(self.bestArchives)

	def unpackBaseline(self):
		return self.unpack(self.baselineArchives)

	def unpackBest(self):
		return self.unpack(self.bestArchives)

