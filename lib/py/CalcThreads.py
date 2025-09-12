#import sys
#import os
import threading
import os, time

optimization_rlock = threading.RLock()
HardDrive_rlock = threading.RLock()
Output_rlock = threading.RLock()



def is_locked(filepath):
	"""Checks if a file is locked by opening it in append mode.
	If no exception thrown, then the file is not locked.
	https://www.calazan.com/how-to-check-if-a-file-is-locked-in-python/
	"""
	locked = None
	file_object = None
	if os.path.exists(filepath):
		with HardDrive_rlock:
			try:
				buffer_size = 8
				# Opening file in append mode and read the first 8 characters.
				file_object = open(filepath, 'a', buffer_size)
				if file_object:
					locked = False
			except IOError as message:
				print(("File is locked (unable to open in append mode). {0}.".format(message)))
				locked = True
			finally:
				if file_object:
					file_object.close()
	else:
		print(("{0} not found.".format(filepath)))
	return locked

def wait_for_file(filepath, wait_time=0.02, wait_time_count=500):
	"""Checks if the file are ready.
	"""
	locked = None
	if os.path.exists(filepath):
		n=0
		while is_locked(filepath) and (n<wait_time_count):            
			time.sleep(wait_time)
			n +=1
		locked = is_locked(filepath)
	return locked


