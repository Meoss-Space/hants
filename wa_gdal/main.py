# -*- coding: utf-8 -*-
"""
Authors: Gonzalo E. Espinoza-Dávalos, Wim G.M. Bastiaanssen, Boaz Bett, and
         Xueliang Cai
         IHE Delft 2017
Contact: g.espinoza@un-ihe.org
Repository: https://github.com/gespinoza/hants
Module: hants
"""
from copy import deepcopy
from datetime import datetime
import math
import os
import tempfile
import warnings

import netCDF4
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from .davgis.functions import Spatial_Reference, List_Datasets, Clip, Resample, Raster_to_Array, NetCDF_to_Raster


def run_HANTS(rasters_path_inp, name_format, start_date, end_date, latlim, lonlim, cellsize, nc_path, nb, nf, HiLo, low, high, fet, dod, delta, epsg=4326, fill_val=-9999.0, rasters_path_out=None, export_hants_only=False):
    '''
    This function runs the python implementation of the HANTS algorithm. It
    takes a folder with geotiffs raster data as an input, creates a netcdf
    file, and optionally export the data back to geotiffs.
    '''
    create_netcdf(rasters_path_inp, name_format, start_date, end_date, latlim, lonlim, cellsize, nc_path, epsg, fill_val)
    HANTS_netcdf(nc_path, nb, nf, HiLo, low, high, fet, dod, delta, fill_val)

    if rasters_path_out:
        export_tiffs(rasters_path_out, nc_path, name_format, export_hants_only)

    return nc_path


def create_netcdf(rasters_path, name_format, start_date, end_date, latlim, lonlim, cellsize, nc_path, epsg=4326, fill_val=-9999.0):
    '''
    This function creates a netcdf file from a folder with geotiffs rasters to
    be used to run HANTS.
    '''
    # Latitude and longitude
    lat_ls = np.arange(latlim[0] + 0.5*cellsize, latlim[1] + 0.5*cellsize, cellsize)[::-1]
    lon_ls = np.arange(lonlim[0] + 0.5*cellsize, lonlim[1] + 0.5*cellsize, cellsize)

    lat_n, lon_n = len(lat_ls), len(lon_ls)

    ll_corner = [lonlim[0], latlim[0]]

    # Rasters
    dates_dt = pd.date_range(start_date, end_date, freq='D')
    dates_ls = [d.strftime('%Y%m%d') for d in dates_dt]
    ras_ls = List_Datasets(rasters_path, 'tif')

    # Cell code
    code_ls = np.array([np.arange(x, x + lon_n) for x in range(1, lat_n * lon_n, lon_n)])

    empty_vec = np.full((lat_n, lon_n), fill_val)

    print('Creating netCDF file...')
    with netCDF4.Dataset(nc_path, 'w', format='NETCDF4') as nc_file:

        # Dimensions
        nc_file.createDimension('latitude', lat_n)
        nc_file.createDimension('longitude', lon_n)
        nc_file.createDimension('time', len(dates_ls))

        # CRS
        crs_var = nc_file.createVariable('crs', 'i4')
        crs_var.grid_mapping_name = 'latitude_longitude'
        crs_var.crs_wkt = Spatial_Reference(epsg)

        # Coordinates
        lat_var = nc_file.createVariable('latitude', 'f8', ('latitude',), fill_value=fill_val)
        lat_var.units = 'degrees_north'
        lat_var.standard_name = 'latitude'
        lat_var[:] = lat_ls

        lon_var = nc_file.createVariable('longitude', 'f8', ('longitude',), fill_value=fill_val)
        lon_var.units = 'degrees_east'
        lon_var.standard_name = 'longitude'
        lon_var[:] = lon_ls

        time_var = nc_file.createVariable('time', 'i4', ('time',))
        time_var.standard_name = 'time'
        time_var.units = 'days since 1900-01-01'
        time_var.calendar = 'gregorian'
        time_var[:] = netCDF4.date2num([datetime.strptime(d, '%Y%m%d') for d in dates_ls], units='days since 1900-01-01', calendar='gregorian')

        code_var = nc_file.createVariable('code', 'i4', ('latitude', 'longitude'), fill_value=int(fill_val))
        code_var[:] = code_ls

        outliers_var = nc_file.createVariable('outliers', 'i4', ('latitude', 'longitude', 'time'), fill_value=fill_val)
        outliers_var.long_name = 'outliers'

        original_var = nc_file.createVariable('original_values', 'f8', ('latitude', 'longitude', 'time'), fill_value=fill_val)
        original_var.long_name = 'original values'

        hants_var = nc_file.createVariable('hants_values', 'f8', ('latitude', 'longitude', 'time'), fill_value=fill_val)
        hants_var.long_name = 'hants values'

        combined_var = nc_file.createVariable('combined_values', 'f8', ('latitude', 'longitude', 'time'), fill_value=fill_val)
        combined_var.long_name = 'combined values'

        print('\tVariables created')
        print('\tExtracting data from rasters...')

        bbox = [lonlim[0], latlim[0], lonlim[1], latlim[1]]

        with tempfile.TemporaryDirectory() as temp_dir:
            for tt, date_str in enumerate(dates_ls):
                ras = name_format.format(date_str)

                if ras in ras_ls:
                    # Resample
                    ras_resampled = os.path.join(temp_dir, f'r_{ras}')
                    Resample(os.path.join(rasters_path, ras), ras_resampled, cellsize)
                    # Clip
                    ras_clipped = os.path.join(temp_dir, f'c_{ras}')
                    Clip(ras_resampled, ras_clipped, bbox)
                    # Raster to Array
                    array = Raster_to_Array(ras_resampled, ll_corner, lon_n, lat_n, values_type='float32')
                    # Store values
                    original_var[:, :, tt] = array
                else:
                    original_var[:, :, tt] = empty_vec

    print('NetCDF file created')
    return nc_path


def HANTS_netcdf(nc_path, nb, nf, HiLo, low, high, fet, dod, delta,
                 fill_val=-9999.0):
    '''
    This function runs the python implementation of the HANTS algorithm. It
    takes the input netcdf file and fills the 'hants_values',
    'combined_values', and 'outliers' variables.
    '''
    with netCDF4.Dataset(nc_path, 'r+') as nc_file:

        time_var = nc_file.variables['time'][:]
        original_values = nc_file.variables['original_values'][:]
        lat_values = nc_file.variables['latitude'][:]
        lon_values = nc_file.variables['longitude'][:]

        rows, cols, ztime = original_values.shape
        size_st = rows * cols
        ni = len(time_var)
        ts = list(range(ni))

        values_hants   = np.full((rows, cols, ztime), np.nan)
        outliers_hants = np.full((rows, cols, ztime), np.nan)

        print('Running HANTS...')
        for counter, (m, n) in enumerate(((m, n) for m in range(rows) for n in range(cols)), start=1):

            print(f'\t{counter}/{size_st}\tlat: {lat_values[m]}\tlon: {lon_values[n]}')

            y = np.array(original_values[m, n, :], dtype=np.float64)
            y[~np.isfinite(y)] = fill_val

            yr, outliers = HANTS(ni, nb, nf, y, ts, HiLo, low, high, fet, dod, delta, fill_val)

            values_hants[m, n, :] = yr
            outliers_hants[m, n, :] = outliers

        nc_file.variables['hants_values'][:]    = values_hants
        nc_file.variables['outliers'][:]        = outliers_hants
        nc_file.variables['combined_values'][:] = np.where(outliers_hants, values_hants, original_values)


def HANTS_singlepoint(nc_path, point, nb, nf, HiLo, low, high, fet, dod, delta, fill_val=-9999.0):
    '''
    This function runs the python implementation of the HANTS algorithm for a
    single point (lat, lon). It plots the fit and returns a data frame with
    the 'original' and the 'hants' time series.
    '''
    lonx, latx = point

    with netCDF4.Dataset(nc_path, 'r') as nc_file:
        time_var = nc_file.variables['time']
        time = _read_time(time_var)

        lat = nc_file.variables['latitude'][:]
        lon = nc_file.variables['longitude'][:]
        lonx, latx = _clamp_point(lonx, latx, lon, lat)

        # Get lat-lon index in the netcdf file
        lat_i, lon_i = _nearest_indices(lat, lon, latx, lonx)
        lat_closest = float(lat[lat_i])
        lon_closest = float(lon[lon_i])

        original_values = np.array(nc_file.variables['original_values'][lat_i, lon_i, :], dtype=np.float64)

    ni = len(time)
    ts = list(range(ni))

    y = original_values.copy()
    y[~np.isfinite(y)] = fill_val

    hants_values, outliers = HANTS(ni, nb, nf, y, ts, HiLo, low, high, fet, dod, delta, fill_val)

    original_values[original_values == fill_val] = np.nan
    hants_values = np.where(np.isfinite(hants_values), hants_values, np.nan)

    _plot_series(time, original_values, hants_values, lon_closest, lat_closest)

    return pd.DataFrame({'time': time, 'original': original_values, 'hants': hants_values})


def HANTS(ni, nb, nf, y, ts, HiLo, low, high, fet, dod, delta, fill_val):
    '''
    This function applies the Harmonic ANalysis of Time Series (HANTS)
    algorithm originally developed by the Netherlands Aerospace Centre (NLR)
    (http://www.nlr.org/space/earth-observation/).

    This python implementation was based on two previous implementations
    available at the following links:
    https://codereview.stackexchange.com/questions/71489/harmonic-analysis-of-time-series-applied-to-arrays
    http://nl.mathworks.com/matlabcentral/fileexchange/38841-matlab-implementation-of-harmonic-analysis-of-time-series--hants-
    '''
    nr = min(2*nf + 1, ni)
    noutmax = ni - nr - dod

    mat = np.zeros((nr, ni))
    yr = np.zeros((ni, 1))
    outliers = np.zeros((1, len(y)))

    sHiLo = {'Hi': -1, 'Lo': 1}.get(HiLo, 0)

    mat[0, :] = 1.0
    ang = 2 * math.pi * np.arange(nb) / nb
    cs, sn = np.cos(ang), np.sin(ang)

    i = np.arange(1, nf+1)
    for j in np.arange(ni):
        index = np.mod(i*ts[j], nb)
        mat[2 * i-1, j] = cs.take(index)
        mat[2 * i, j] = sn.take(index)

    p = np.ones_like(y)
    bool_out = (y < low) | (y > high)
    p[bool_out] = 0
    outliers[bool_out.reshape(1, y.shape[0])] = 1
    nout = np.sum(p == 0)

    if nout > noutmax:
        if not np.isclose(y, fill_val).any():
            raise ValueError("Not enough data points.")

        ready = np.array([True])
        yr = y
        outliers = np.full(y.shape[0], fill_val, dtype=int)

    else:
        ready = np.zeros(y.shape[0], dtype=bool)
    nloop = 0

    while not ready.all() and nloop < ni:
        nloop += 1
        za = mat @ (p * y)
        A = (mat @ np.diag(p) @ mat.T) + np.identity(nr) * delta
        A[0, 0] -= delta

        zr = np.linalg.solve(A, za)
        yr = mat.T @ zr

        diffVec = sHiLo * (yr - y)
        err = p * diffVec

        err_ls = list(err)
        err_sort = deepcopy(err)
        err_sort.sort()

        rankVec = [err_ls.index(f) for f in err_sort]

        maxerr = diffVec[rankVec[-1]]
        ready = (maxerr <= fet) | (nout == noutmax)

        if (not ready):
            i = ni - 1
            j = rankVec[i]
            while ((p[j]*diffVec[j] > 0.5*maxerr) & (nout < noutmax)):
                p[j] = 0
                outliers[0, j] = 1
                nout += 1
                i -= 1
                if i == 0:
                    j = 0
                else:
                    j = 1

    return [yr, outliers]


def export_tiffs(rasters_path_out, nc_path, name_format,
                 export_hants_only=False):
    '''
    This function exports the output of the HANTS analysis.
    If 'export_hants_only' is False (default), the output rasters have the best
    value available. Therefore, the cells in the output rasters will have the
    original value for the cells that are not outliers and the hants values for
    the cells that are outliers or the cells where data is not available.
    If 'export_hants_only' is True, the exported rasters have the values
    obtained by the HANTS algorithm disregarding of the original values.
    '''
    print('Exporting...')
    os.makedirs(rasters_path_out, exist_ok=True)  # plus pythonique que if not exists

    variable_selected = 'hants_values' if export_hants_only else 'combined_values'

    with netCDF4.Dataset(nc_path, 'r') as nc_file:
        time_values = nc_file.variables['time'][:]

    for yyyymmdd in time_values:
        print(f'\t{yyyymmdd}')
        output_name = os.path.join(rasters_path_out, name_format.format(yyyymmdd))
        NetCDF_to_Raster(input_nc=nc_path, output_tiff=output_name, ras_variable=variable_selected, x_variable='longitude', y_variable='latitude', crs={'variable': 'crs', 'wkt': 'crs_wkt'}, time={'variable': 'time', 'value': yyyymmdd})

    print('Done')
    return rasters_path_out


def plot_point(nc_path, point, ylim=None):
    '''
    This function plots the original time series and the HANTS time series.
    It can be used to assess the fit.
    '''
    lonx, latx = point

    with netCDF4.Dataset(nc_path, 'r') as nc_file:
        time = _read_time(nc_file.variables['time'])

        lat = nc_file.variables['latitude'][:]
        lon = nc_file.variables['longitude'][:]
        lonx, latx = _clamp_point(lonx, latx, lon, lat)

        lat_i, lon_i = _nearest_indices(lat, lon, latx, lonx)
        lat_closest = float(lat[lat_i])
        lon_closest = float(lon[lon_i])

        values_o = np.array(nc_file.variables['original_values'][lat_i, lon_i, :], dtype=np.float64)
        values_h = np.array(nc_file.variables['hants_values'][lat_i, lon_i, :],    dtype=np.float64)

    values_o[values_o == -9999.0] = np.nan
    values_h[values_h == -9999.0] = np.nan

    if ylim is None:
        top    = 1.15 * max(np.nanmax(values_o), np.nanmax(values_h))
        bottom = 1.15 * min(np.nanmin(values_o), np.nanmin(values_h))
        ylim = [bottom, top]

    _plot_series(time, values_o, values_h, lon_closest, lat_closest, ylim)
    return True


def makediag3d(M):
    '''
    Computing diagonal for each row of a 2d array.
    Reference: http://stackoverflow.com/q/27214027/2459096
    '''
    b = np.zeros((M.shape[0], M.shape[1] * M.shape[1]))
    b[:, ::M.shape[1] + 1] = M
    return b.reshape(M.shape[0], M.shape[1], M.shape[1])


# ---------------------------------------------------------------------------
# Fonctions helpers privées (évite la duplication de code)
# ---------------------------------------------------------------------------

def _read_time(time_var):
    '''Convertit une variable netCDF4 time (entiers) en liste de pd.Timestamp.'''
    return [pd.Timestamp(netCDF4.num2date(t, units=time_var.units, calendar=time_var.calendar).strftime('%Y-%m-%d')) for t in time_var[:]]


def _clamp_point(lonx, latx, lon, lat):
    '''Ramène un point à l'intérieur de l'emprise du netCDF si nécessaire.'''
    lon_min, lon_max = float(lon.min()), float(lon.max())
    lat_min, lat_max = float(lat.min()), float(lat.max())

    if not (lon_min < lonx < lon_max) or not (lat_min < latx < lat_max):
        warnings.warn('The point lies outside the extent of the netcdf file. The closest cell is plotted.')
        lonx = float(np.clip(lonx, lon_min, lon_max))
        latx = float(np.clip(latx, lat_min, lat_max))

    return lonx, latx


def _nearest_indices(lat, lon, latx, lonx):
    '''Retourne les indices (lat_i, lon_i) de la cellule la plus proche.'''
    lat_i = int(np.abs(lat - latx).argmin())
    lon_i = int(np.abs(lon - lonx).argmin())
    return lat_i, lon_i


def _plot_series(time, values_o, values_h, lon_closest, lat_closest, ylim=None):
    '''Trace les séries originale et HANTS.'''
    if ylim is None:
        top    = 1.15 * max(np.nanmax(values_o), np.nanmax(values_h))
        bottom = 1.15 * min(np.nanmin(values_o), np.nanmin(values_h))
        ylim = [bottom, top]

    fig, ax = plt.subplots()
    ax.plot(time, values_h, 'r-', label='HANTS')
    ax.plot(time, values_o, 'b.', label='Original data')
    ax.set_ylim(ylim)
    ax.legend(loc=4)
    ax.set_xlabel('time')
    ax.set_ylabel('values')
    ax.set_title(f'Point: lon {lon_closest:.2f}, lat {lat_closest:.2f}')
    ax.set_aspect(0.5 * (time[-1] - time[0]).days / (ylim[1] - ylim[0]))
    fig.autofmt_xdate()
    plt.show()