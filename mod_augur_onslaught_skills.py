# -*- coding: utf-8 -*-
import BigWorld
from debug_utils import LOG_NOTE

MOD_VERSION = '0.7.3'

ICON_ALIASES = {
    'comp7_point_recon': 'comp7_recon',
    'comp7_artillery_support': 'comp7_redline',
    'comp7_risky_attack_heal': 'comp7_risky_attack',
}

_is_tab_open = False
_last_levels = {}
_stats_ctrl_ref = None

def _resolve_icon_name(skill_name):
    return ICON_ALIASES.get(skill_name, skill_name)

def _refresh_panel():
    try:
        if _stats_ctrl_ref is not None:
            arena_dp = _stats_ctrl_ref.sessionProvider.getArenaDP()
            if arena_dp is not None:
                _stats_ctrl_ref.invalidateVehiclesInfo(arena_dp)
    except Exception as e:
        LOG_NOTE('[augur.onslaught_skills v{}] Refresh error: {}'.format(MOD_VERSION, e))

def _hook_onslaught():
    try:
        from constants import ARENA_PERIOD
        from items import vehicles
        from gui.battle_control.arena_info.arena_vos import Comp7Keys
        from gui.Scaleform.daapi.view.battle.comp7.stats_exchange import Comp7VehicleInfoComponent, Comp7StatisticsDataController
        from gui.Scaleform.daapi.view.battle.comp7.page import Comp7BattlePage
        from gui.Scaleform.daapi.view.battle.comp7.players_panel import PlayersPanel as Comp7PlayersPanel
        from gui.Scaleform.settings import ICONS_SIZES

        # 1. Запоминаем контроллер статистики боя
        orig_startControl = Comp7StatisticsDataController.startControl
        def new_startControl(self, battleCtx, arenaVisitor):
            global _stats_ctrl_ref, _last_levels, _is_tab_open
            _stats_ctrl_ref = self
            _last_levels = {}
            _is_tab_open = False
            return orig_startControl(self, battleCtx, arenaVisitor)
        Comp7StatisticsDataController.startControl = new_startControl

        orig_stopControl = Comp7StatisticsDataController.stopControl
        def new_stopControl(self):
            global _stats_ctrl_ref
            _stats_ctrl_ref = None
            return orig_stopControl(self)
        Comp7StatisticsDataController.stopControl = new_stopControl

        # 2. Принудительно обновляем уши при старте боя (после окончания отсчёта)
        orig_setPeriod = Comp7PlayersPanel.setPeriod
        def new_setPeriod(self, period):
            res = orig_setPeriod(self, period)
            if period == ARENA_PERIOD.BATTLE:
                BigWorld.callback(0.2, _refresh_panel)
            return res
        Comp7PlayersPanel.setPeriod = new_setPeriod

        # 3. Точный перехват открытия/закрытия окна по Tab в Comp7BattlePage
        orig_toggleFullStats = Comp7BattlePage._toggleFullStats
        def new_toggleFullStats(self, isShown, permanent=None, tabAlias=None):
            global _is_tab_open
            _is_tab_open = bool(isShown)
            if _is_tab_open:
                _refresh_panel()
            res = orig_toggleFullStats(self, isShown, permanent=permanent, tabAlias=tabAlias)
            if not _is_tab_open:
                _refresh_panel()
            return res
        Comp7BattlePage._toggleFullStats = new_toggleFullStats

        # 4. Подменяем нашивку в ушах на иконку навыка (только когда Tab закрыт!)
        orig_addVehicleInfo = Comp7VehicleInfoComponent.addVehicleInfo

        def new_addVehicleInfo(self, vInfoVO, overrides):
            orig_addVehicleInfo(self, vInfoVO, overrides)
            try:
                if not vInfoVO.isAlive():
                    return

                is_enemy = vInfoVO.isEnemy()
                veh_id = vInfoVO.vehicleID
                role_skill = vInfoVO.gameModeSpecific.getValue(Comp7Keys.ROLE_SKILL, default=0)
                selected_skill = getattr(vInfoVO, 'selectedComp7Skill', 0)
                eq_id = role_skill or selected_skill

                skill_name = ''
                if eq_id:
                    eq = vehicles.g_cache.equipments().get(eq_id)
                    if eq is not None:
                        skill_name = eq.name
                if not skill_name:
                    skill_name = self._data.get('equipmentName', '')

                skill_level = 0 if is_enemy else self._data.get('skillLevel', 0)

                # Когда Tab открыт — явно очищаем badge, если у игрока не было родного жетона
                if _is_tab_open:
                    if not is_enemy:
                        _last_levels[veh_id] = skill_level
                    if 'badge' not in self._data:
                        self._data['badge'] = None
                        self._data['hasSelectedBadge'] = False
                    return

                if skill_name:
                    icon_name = _resolve_icon_name(skill_name)
                    if not is_enemy and skill_level in (1, 2, 3):
                        icon_path = '../maps/icons/augur_skills/{}/{}.png'.format(skill_level, icon_name)
                    else:
                        icon_path = '../maps/icons/roleExp/roles/24x24/{}.png'.format(icon_name)

                    self._data['badge'] = {
                        'icon': icon_path,
                        'content': None,
                        'sizeContent': ICONS_SIZES.X24,
                        'isDynamic': False,
                        'isAtlasSource': False
                    }
                    self._data['hasSelectedBadge'] = True

                    if not is_enemy:
                        prev_lvl = _last_levels.get(veh_id)
                        _last_levels[veh_id] = skill_level
                        if prev_lvl is not None and prev_lvl != skill_level:
                            BigWorld.callback(0.05, _refresh_panel)
            except Exception as e:
                LOG_NOTE('[augur.onslaught_skills v{}] Format error: {}'.format(MOD_VERSION, e))

        Comp7VehicleInfoComponent.addVehicleInfo = new_addVehicleInfo
        LOG_NOTE('[augur.onslaught_skills v{}] Successfully initialized!'.format(MOD_VERSION))
    except Exception as e:
        LOG_NOTE('[augur.onslaught_skills v{}] Init error: {}'.format(MOD_VERSION, e))

BigWorld.callback(0.1, _hook_onslaught)
