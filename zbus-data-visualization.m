% This sample script can be used to load data from the "ZTBus" dataset and
% create exemplary visualizations.

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% This program is free software: you can redistribute it and/or modify it
% under the terms of the GNU General Public License as published by the
% Free Software Foundation, either version 3 of the License, or (at your
% option) any later version.
% 
% This program is distributed in the hope that it will be useful, but
% WITHOUT ANY WARRANTY; without even the implied warranty of
% MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General
% Public License for more details.
% 
% You should have received a copy of the GNU General Public License along
% with this program. If not, see <https://www.gnu.org/licenses/>.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

clc
clearvars
close all

dataDir = uigetdir('', 'Pick directory where the data is located.');

%% Locate and load mission data:
missionDataFileCandidates = dir(fullfile(dataDir, '**', 'B183_2021-03-07_08-16-57_2021-03-07_17-53-13.csv'));
assert(length(missionDataFileCandidates) == 1, ...
    'Expected to find exactly one file, but found %i.', length(missionDataFileCandidates));

missionDataFile = fullfile(missionDataFileCandidates.folder, missionDataFileCandidates.name);

missionFileOpts = detectImportOptions(missionDataFile, 'Delimiter', ',');
missionFileOpts = missionFileOpts.setvartype('time_iso', 'datetime');
missionFileOpts = missionFileOpts.setvaropts('time_iso', 'InputFormat', 'yyyy-MM-dd''T''HH:mm:ssZZZZZ', 'TimeZone', 'UTC');

missionData = readtable(missionDataFile, missionFileOpts);

%% Locate and load metadata:
metaDataFileCandidates = dir(fullfile(dataDir, '**', 'metaData.csv'));
assert(length(metaDataFileCandidates) == 1, ...
    'Expected to find exactly one file, but found %i.', length(metaDataFileCandidates));

metaDataFile = fullfile(metaDataFileCandidates.folder, metaDataFileCandidates.name);

metaDataFileOpts = detectImportOptions(metaDataFile, 'Delimiter', ',');
metaDataFileOpts = metaDataFileOpts.setvartype('busRoute', 'char');
metaDataFileOpts = metaDataFileOpts.setvartype('startTime_iso', 'datetime');
metaDataFileOpts = metaDataFileOpts.setvaropts('startTime_iso', 'InputFormat', 'yyyy-MM-dd''T''HH:mm:ssZZZZZ', 'TimeZone', 'UTC');
metaDataFileOpts = metaDataFileOpts.setvartype('endTime_iso', 'datetime');
metaDataFileOpts = metaDataFileOpts.setvaropts('endTime_iso', 'InputFormat', 'yyyy-MM-dd''T''HH:mm:ssZZZZZ', 'TimeZone', 'UTC');

metaData = readtable(metaDataFile, metaDataFileOpts);

%% Geographic plot

lonLim = [8.531, 8.536];
latLim = [47.397, 47.399];

figure(1)
geoplot(missionData.gnss_latitude * 180/pi, missionData.gnss_longitude * 180/pi)
geolimits(latLim, lonLim)

%% Slow timescale plot

wholeDayTimeOffsetFig2 = dateshift(missionData.time_iso(1), 'start', 'day');

nPlotsFig2 = 3;
plotIdxFig2 = 1;

figure(2)

axFig2(plotIdxFig2) = subplot(nPlotsFig2, 1, plotIdxFig2); plotIdxFig2 = plotIdxFig2 + 1;
hold on;box on;grid on;
plot(hours(missionData.time_iso - wholeDayTimeOffsetFig2), missionData.gnss_altitude, 'DisplayName', 'altitude')
ylabel('Altitude [m]')

axFig2(plotIdxFig2) = subplot(nPlotsFig2, 1, plotIdxFig2); plotIdxFig2 = plotIdxFig2 + 1;
hold on;box on;grid on;
plot(hours(missionData.time_iso - wholeDayTimeOffsetFig2), missionData.itcs_numberOfPassengers, 'o', 'DisplayName', 'number of passengers')
ylabel('Number of passengers [-]')

axFig2(plotIdxFig2) = subplot(nPlotsFig2, 1, plotIdxFig2); plotIdxFig2 = plotIdxFig2 + 1;
hold on;box on;grid on;
plot(hours(missionData.time_iso - wholeDayTimeOffsetFig2), missionData.temperature_ambient - 273.15, 'DisplayName', 'ambient temperature')
ylabel('Ambient temperature [C]')
xlabel(sprintf('Time on %s [h]', char(missionData.time_iso(1), 'uuuu-MM-dd')))

linkaxes(axFig2, 'x');

%% Fast timescale plot

timeStartFig3 = datetime(2021, 03, 07, 09, 20, 00, 'TimeZone', 'UTC');
timeEndFig3 = datetime(2021, 03, 07, 09, 23, 20, 'TimeZone', 'UTC');

figure(3)

nPlotsFig3 = 5;
plotIdxFig3 = 1;

axFig3(plotIdxFig3) = subplot(nPlotsFig3, 1, plotIdxFig3); plotIdxFig3 = plotIdxFig3 + 1;
hold on;box on;grid on;
plot(seconds(missionData.time_iso - timeStartFig3), missionData.traction_tractionForce/1e3, 'DisplayName', 'traction force')
ylabel('Traction force [kN]')

axFig3(plotIdxFig3) = subplot(nPlotsFig3, 1, plotIdxFig3); plotIdxFig3 = plotIdxFig3 + 1;
hold on;box on;grid on;
plot(seconds(missionData.time_iso - timeStartFig3), missionData.electric_powerDemand/1e3, 'DisplayName', 'power demand')
ylabel('Power demand [kW]')

axFig3(plotIdxFig3) = subplot(nPlotsFig3, 1, plotIdxFig3); plotIdxFig3 = plotIdxFig3 + 1;
hold on;box on;grid on;
plot(seconds(missionData.time_iso - timeStartFig3), missionData.traction_brakePressure/1e5, 'DisplayName', 'brake pressure')
ylabel('Brake pressure [bar]')

axFig3(plotIdxFig3) = subplot(nPlotsFig3, 1, plotIdxFig3); plotIdxFig3 = plotIdxFig3 + 1;
hold on;box on;grid on;
plot(seconds(missionData.time_iso - timeStartFig3), missionData.odometry_wheelSpeed_fr, 'DisplayName', 'Wheel speed FR')
plot(seconds(missionData.time_iso - timeStartFig3), missionData.odometry_wheelSpeed_fl, 'DisplayName', 'Wheel speed FL')
legend();
ylabel('Wheel speed [m/s]')

axFig3(plotIdxFig3) = subplot(nPlotsFig3, 1, plotIdxFig3); plotIdxFig3 = plotIdxFig3 + 1;
hold on;box on;grid on;
plot(seconds(missionData.time_iso - timeStartFig3), missionData.odometry_steeringAngle / pi * 180, 'DisplayName', 'Steering angle')
plot(seconds(missionData.time_iso - timeStartFig3), missionData.odometry_articulationAngle / pi * 180, 'DisplayName', 'Articulation angle')
legend();
ylabel('Angle [deg]')
xlabel('Time [s]')
xlabel(sprintf('Time after %s [s]', char(timeStartFig3, 'uuuu-MM-dd hh:mm:ss')))

linkaxes(axFig3, 'x');

xlim([0, seconds(timeEndFig3 - timeStartFig3)])

%% Stop names

isStop = isfinite(missionData.itcs_numberOfPassengers);

timeStartFig4 = datetime(2021, 03, 07, 10, 00, 00, 'TimeZone', 'UTC');
timeEndFig4 = datetime(2021, 03, 07, 10, 25, 00, 'TimeZone', 'UTC');
isInRangeFig4 = missionData.time_iso >= timeStartFig4 & missionData.time_iso <= timeEndFig4;

nPlotsFig4 = 2;
plotIdxFig4 = 1;

figure(4)

axFig4(plotIdxFig4) = subplot(nPlotsFig4, 1, plotIdxFig4); plotIdxFig4 = plotIdxFig4 + 1;
hold on;box on;grid on;
stem(seconds(missionData.time_iso(isInRangeFig4) - timeStartFig4), missionData.itcs_numberOfPassengers(isInRangeFig4), 'DisplayName', 'number of passengers')
ylabel('Number of passengers [-]')
text(seconds(missionData.time_iso(isStop & isInRangeFig4) - timeStartFig4), missionData.itcs_numberOfPassengers(isStop & isInRangeFig4) + 1, ...
    missionData.itcs_stopName(isStop & isInRangeFig4), 'VerticalAlignment', 'middle', 'HorizontalAlignment', 'left', 'Rotation', 90)

axFig4(plotIdxFig4) = subplot(nPlotsFig4, 1, plotIdxFig4); plotIdxFig4 = plotIdxFig4 + 1;
hold on;box on;grid on;
plot(seconds(missionData.time_iso(isInRangeFig4) - timeStartFig4), missionData.odometry_vehicleSpeed(isInRangeFig4), 'DisplayName', 'vehicle speed')
shadeXRange(seconds(missionData.time_iso(isInRangeFig4) - timeStartFig4), logical(missionData.status_doorIsOpen(isInRangeFig4)), 'k', 'FaceAlpha', 0.25, 'LineStyle', 'none', 'DisplayName', 'door is open')
ylabel('Driving speed [m/s]')
legend()

linkaxes(axFig4, 'x');

xlim([0, seconds(timeEndFig4-timeStartFig4)])


%% Meta data plot

startTimeMonth = dateshift(metaData.startTime_iso, 'start', 'month');
binLabels = (min(startTimeMonth):calmonths(1):max(startTimeMonth))';
binLabels.Format = 'uuuu-MM';
edges = [binLabels; dateshift(max(startTimeMonth) + days(40), 'start', 'month')];

[N, ~, BIN] = histcounts(metaData.startTime_iso, edges);
drivenDistance = arrayfun(@(i) sum(metaData.drivenDistance(BIN == i)), 1:length(binLabels));
energyConsumption = arrayfun(@(i) sum(metaData.energyConsumption(BIN == i)), 1:length(binLabels));
meanNumberOfPassengers = arrayfun(@(i) mean(metaData.itcs_numberOfPassengers_mean(BIN == i)), 1:length(binLabels)); 

nPlotsFig5 = 4;
plotIdxFig5 = 1;

figure(5)

axFig5(plotIdxFig5) = subplot(1, nPlotsFig5, plotIdxFig5); plotIdxFig5 = plotIdxFig5 + 1;
hold on;box on;grid on;
barh(binLabels, N);
title('# missions')

axFig5(plotIdxFig5) = subplot(1, nPlotsFig5, plotIdxFig5); plotIdxFig5 = plotIdxFig5 + 1;
hold on;box on;grid on;
barh(binLabels, drivenDistance / 1e3);
title('driven distance [km]')
yticklabels([])

axFig5(plotIdxFig5) = subplot(1, nPlotsFig5, plotIdxFig5); plotIdxFig5 = plotIdxFig5 + 1;
hold on;box on;grid on;
barh(binLabels, meanNumberOfPassengers);
title('mean # pass.')
yticklabels([])

axFig5(plotIdxFig5) = subplot(1, nPlotsFig5, plotIdxFig5); plotIdxFig5 = plotIdxFig5 + 1;
hold on;box on;grid on;
barh(binLabels, energyConsumption ./ drivenDistance / 3.6e3);
title('mean energy [kWh/km]')
yticklabels([])

linkaxes(axFig5, 'y');

set(axFig5, 'YTick', binLabels)
set(axFig5, 'YDir', 'reverse')


%% functions

function shadeXRange(queryPoints, fillLogical, varargin)

axHandle = gca;

if ~any(fillLogical)
    fill(axHandle, [], [], varargin{:});

else

    ylimValues = get(axHandle, 'YLim');

    [xVectors, yVectors] = findStartAndEndValues(queryPoints, fillLogical, ylimValues);

    [rows, cols] = size(yVectors);
    yOffset = 0.1 * (max(ylim) - min(ylim));
    for i=1:cols
        xReshaped((i-1)*rows+1) = xVectors(1, i);
        xReshaped((i-1)*rows+2) = xVectors(4, i);
        xReshaped((i-1)*rows+3) = xVectors(3, i);
        xReshaped((i-1)*rows+4) = xVectors(2, i);
        
        yReshaped((i-1)*rows+1) = yVectors(1, i)-yOffset;
        yReshaped((i-1)*rows+2) = yVectors(4, i)+yOffset;
        yReshaped((i-1)*rows+3) = yVectors(3, i)+yOffset;
        yReshaped((i-1)*rows+4) = yVectors(2, i)-yOffset;
    end
    
    xVectors = xReshaped;
    yVectors = yReshaped;
    fill(axHandle, xVectors, yVectors, varargin{:});

    ylim(axHandle, ylimValues)
end % if

end % function

function [currentStartIdx, currentEndIdx] = findStartEndIdx(fillLogical)

currentStartIdx = find(fillLogical, 1);
currentEndIdxAfterStart = find(~fillLogical(currentStartIdx+1:end), 1);

currentEndIdx = currentEndIdxAfterStart + currentStartIdx;

if ~isempty(currentStartIdx) && isempty(currentEndIdxAfterStart) && (currentStartIdx ~= length(fillLogical))
    currentEndIdx = length(fillLogical);
end % if

end % function

function [xVectors, yVectors] = findStartAndEndValues(queryPoints, fillLogical, ylimValues)

xVectors = [];
yVectors = [];

while true
    
    if isempty(fillLogical)
        break;
    end % if
    
    [currentStartIdx, currentEndIdx] = findStartEndIdx(fillLogical);
    
    if isempty(currentStartIdx) || isempty(currentEndIdx)
        break;
    end % if
    
    currentX = [queryPoints(currentStartIdx); queryPoints(currentEndIdx); ...
        queryPoints(currentEndIdx); queryPoints(currentStartIdx)];
    currentY = [ylimValues(1); ylimValues(1); ylimValues(2); ylimValues(2)];
    
    xVectors = [xVectors, currentX];
    yVectors = [yVectors, currentY];
    
    fillLogical(1:currentEndIdx) = [];
    queryPoints(1:currentEndIdx) = [];
    
end % while

end % function