from dir.mainDir import mainDir
from dir.epgDir import epgDir
from dir.allTasksDir import allTasksDir
from dir.routineDir import routineDir
from dir.settingsDir import settingsDir
from dir.investDir import investDir
from dir.gameDir import gameDir
from box import Box

dirs = Box({
    'main': mainDir,
    'epg': epgDir,
    'allTasks': allTasksDir,
    'routine': routineDir,
    'settings': settingsDir,
    'invest': investDir,
    'game': gameDir,
})
