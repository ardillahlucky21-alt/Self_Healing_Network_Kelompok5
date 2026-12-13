import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3

from config import BASELINE, BASELINE_COOKIE, BASELINE_PRIORITY


class BaselineApp(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def on_switch_connect(self, ev):
        dp = ev.msg.datapath
        ofp, parser = dp.ofproto, dp.ofproto_parser
        # table-miss: paket tak dikenal dikirim ke controller (dipakai topology discovery)
        self.add_flow(dp, 0, parser.OFPMatch(),
                      [parser.OFPActionOutput(ofp.OFPP_CONTROLLER, ofp.OFPCML_NO_BUFFER)], 0)
        for dst, port in BASELINE.get(dp.id, []):
            self.add_flow(dp, BASELINE_PRIORITY, parser.OFPMatch(eth_dst=dst),
                          [parser.OFPActionOutput(port)], BASELINE_COOKIE)
        self.logger.info('Baseline dipasang di s%s', dp.id)

    def add_flow(self, dp, priority, match, actions, cookie):
        ofp, parser = dp.ofproto, dp.ofproto_parser
        inst = [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, actions)]
        dp.send_msg(parser.OFPFlowMod(datapath=dp, cookie=cookie, priority=priority,
                                      match=match, instructions=inst))
