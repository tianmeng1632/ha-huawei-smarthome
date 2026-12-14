"""User-contributed protocol for Huawei product 101t (科沃斯扫地机器人 D36F / Slim3).

设备类型: 扫地机器人 (cleanerRobot), 科沃斯 ECOVACS D36F（超薄三 Slim3）

核心服务 cleanerRobot:
   status       int RW  0=待机 1=清扫中 2=充电中 3=回充中 4=暂停 5=故障
   mode         int RW  0=自动 1=定点 2=沿边
   command      int RW  0=回充 1=清扫 2=暂停 3=上 4=下 5=左 6=右
   battery      int R   电量(%)
   totalNumber / totalArea / totalTime   int R  累计次数 / 面积 / 时间

耗材服务 edge(主刷) / hepa(滤芯) / roll(边刷):  leftTime, leftPer(R) + reset(W, 1=复位)
故障服务 faultDetection:  code / suggestion / phone
其他: cleanRecord(清洁记录)、timer(定时器) —— 结构复杂，未映射

本适配器暴露:
   控制: button 清扫 / 暂停 / 回充 + 方向键 上/下/左/右
   模式: select 清扫模式（自动 / 定点 / 沿边）
   状态: sensor 状态 / 电量 / 累计次数 / 累计面积 / 累计时间 / 故障码
   耗材: sensor 主刷·滤芯·边刷 剩余% + button 复位
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .api import EntitySpec
from .context import DeviceContext

_MODE_OPTIONS = ["自动", "定点", "沿边"]
_MODE_TO_VAL = {name: i for i, name in enumerate(_MODE_OPTIONS)}


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        try:
            return int(round(float(value.strip())))
        except (TypeError, ValueError):
            return None
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 指令 / 动作

async def _cmd_recharge(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 0})


async def _cmd_clean(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 1})


async def _cmd_pause(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 2})


async def _dir_up(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 3})


async def _dir_down(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 4})


async def _dir_left(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 5})


async def _dir_right(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("cleanerRobot", {"command": 6})


async def _select_mode(context: DeviceContext, data: Mapping[str, Any]) -> None:
    val = _MODE_TO_VAL.get(str(data.get("option")))
    if val is None:
        raise ValueError(f"unsupported option: {data.get('option')}")
    await context.async_send_service("cleanerRobot", {"mode": val})


async def _reset_edge(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("edge", {"reset": 1})


async def _reset_hepa(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("hepa", {"reset": 1})


async def _reset_roll(context: DeviceContext, _data: Mapping[str, Any]) -> None:
    await context.async_send_service("roll", {"reset": 1})


# ---------------------------------------------------------------- 耗材（主刷/滤芯/边刷）

def _consumable_specs(
    context: DeviceContext,
    sid: str,
    label: str,
    reset_action,
) -> list[EntitySpec]:
    if not context.has_service(sid):
        return []

    def left_state(device: DeviceContext) -> Mapping[str, Any]:
        return {"native_value": _as_int(device.value(sid, "leftPer"))}

    return [
        EntitySpec(
            platform="sensor",
            key=f"{sid}_left",
            name=f"{label}剩余",
            state=left_state,
            metadata={"unit": "%", "state_class": "measurement"},
        ),
        EntitySpec(
            platform="button",
            key=f"{sid}_reset",
            name=f"{label}复位",
            state=lambda device: {},
            actions={"press": reset_action},
        ),
    ]


class Product101tAdapter:
    """101t 科沃斯扫地机器人适配器：控制 + 状态 + 耗材。"""

    prod_id = "101t"

    def entities(self, context: DeviceContext) -> tuple[EntitySpec, ...]:
        if context.profile is None:
            return ()

        specs: list[EntitySpec] = []

        # ================= 扫地机主服务 =================
        if context.has_service("cleanerRobot"):

            def status_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _as_int(device.value("cleanerRobot", "status"))}

            def battery_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _as_int(device.value("cleanerRobot", "battery"))}

            def total_number_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _as_int(device.value("cleanerRobot", "totalNumber"))}

            def total_area_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _as_int(device.value("cleanerRobot", "totalArea"))}

            def total_time_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _as_int(device.value("cleanerRobot", "totalTime"))}

            def mode_state(device: DeviceContext) -> Mapping[str, Any]:
                val = _as_int(device.value("cleanerRobot", "mode"))
                return {
                    "current_option": _MODE_OPTIONS[val]
                    if val is not None and 0 <= val < len(_MODE_OPTIONS)
                    else _MODE_OPTIONS[0]
                }

            # ---- 指令按钮 ----
            specs.extend(
                [
                    EntitySpec(
                        platform="button",
                        key="clean",
                        name="开始清扫",
                        state=lambda device: {},
                        actions={"press": _cmd_clean},
                    ),
                    EntitySpec(
                        platform="button",
                        key="pause",
                        name="暂停",
                        state=lambda device: {},
                        actions={"press": _cmd_pause},
                    ),
                    EntitySpec(
                        platform="button",
                        key="recharge",
                        name="回充",
                        state=lambda device: {},
                        actions={"press": _cmd_recharge},
                    ),
                    EntitySpec(
                        platform="button",
                        key="dir_up",
                        name="方向上",
                        state=lambda device: {},
                        actions={"press": _dir_up},
                    ),
                    EntitySpec(
                        platform="button",
                        key="dir_down",
                        name="方向下",
                        state=lambda device: {},
                        actions={"press": _dir_down},
                    ),
                    EntitySpec(
                        platform="button",
                        key="dir_left",
                        name="方向左",
                        state=lambda device: {},
                        actions={"press": _dir_left},
                    ),
                    EntitySpec(
                        platform="button",
                        key="dir_right",
                        name="方向右",
                        state=lambda device: {},
                        actions={"press": _dir_right},
                    ),
                ]
            )

            # ---- 清扫模式 ----
            specs.append(
                EntitySpec(
                    platform="select",
                    key="clean_mode",
                    name="清扫模式",
                    state=mode_state,
                    metadata={"options": _MODE_OPTIONS},
                    actions={"select_option": _select_mode},
                )
            )

            # ---- 状态类 ----
            specs.extend(
                [
                    EntitySpec(
                        platform="sensor",
                        key="status",
                        name="状态",
                        state=status_state,
                        metadata={},
                    ),
                    EntitySpec(
                        platform="sensor",
                        key="battery",
                        name="电量",
                        state=battery_state,
                        metadata={
                            "unit": "%",
                            "device_class": "battery",
                            "state_class": "measurement",
                        },
                    ),
                    EntitySpec(
                        platform="sensor",
                        key="total_number",
                        name="累计清扫次数",
                        state=total_number_state,
                        metadata={},
                    ),
                    EntitySpec(
                        platform="sensor",
                        key="total_area",
                        name="累计清扫面积",
                        state=total_area_state,
                        metadata={"unit": "㎡"},
                    ),
                    EntitySpec(
                        platform="sensor",
                        key="total_time",
                        name="累计清扫时间",
                        state=total_time_state,
                        metadata={"unit": "min"},
                    ),
                ]
            )

        # ================= 耗材 =================
        specs.extend(_consumable_specs(context, "edge", "主刷", _reset_edge))
        specs.extend(_consumable_specs(context, "hepa", "滤芯", _reset_hepa))
        specs.extend(_consumable_specs(context, "roll", "边刷", _reset_roll))

        # ================= 故障码 =================
        if context.has_service("faultDetection"):

            def fault_state(device: DeviceContext) -> Mapping[str, Any]:
                return {"native_value": _as_int(device.value("faultDetection", "code"))}

            specs.append(
                EntitySpec(
                    platform="sensor",
                    key="fault_code",
                    name="故障码",
                    state=fault_state,
                    metadata={},
                )
            )

        return tuple(specs)


ADAPTER = Product101tAdapter()
