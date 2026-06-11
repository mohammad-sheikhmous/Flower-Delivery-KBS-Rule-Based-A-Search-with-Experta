"""
Rule-based A* flower delivery engine using experta.

Important design note:
The search decisions are represented as rules. Small helper methods are used
only for IDs, static grid generation, canonical signatures, aggregation, and presentation.
"""

import collections
import collections.abc
import re

if not hasattr(collections, "Mapping"):
    collections.Mapping = collections.abc.Mapping
# if not hasattr(collections, "MutableMapping"):
#     collections.MutableMapping = collections.abc.MutableMapping
# if not hasattr(collections, "Sequence"):
#     collections.Sequence = collections.abc.Sequence

from experta import KnowledgeEngine, DefFacts, Rule, MATCH, NOT, TEST, AS, L, Fact

from facts import *


class FlowerDeliveryEngine(KnowledgeEngine):
    def __init__(self, flowers, flower_colors):
        super().__init__()
        self.flowers = flowers
        self.flower_colors = flower_colors

        self.node_counter = 0
        self.order_counter = 0
        self.load_plan_counter = 0
        self.unload_plan_counter = 0

    ####################    Start : Mechanical methods: IDs, signatures, aggregation    ####################

    # We had to write these procedural methods because they are secondary methods;
    # it was not important to write them as rules.

    def next_node_id(self):
        self.node_counter += 1
        if self.node_counter > self.max_generated_nodes:
            raise RuntimeError(
                f"Safety stop: generated more than {self.max_generated_nodes} nodes. "
                "Increase max_generated_nodes if needed."
            )
        return f"N{self.node_counter}"

    def next_order(self):
        self.order_counter += 1
        return self.order_counter

    def next_load_plan_id(self):
        self.load_plan_counter += 1
        return f"L{self.load_plan_counter}"

    def next_unload_plan_id(self):
        self.unload_plan_counter += 1
        return f"U{self.unload_plan_counter}"

    def _get_position(self, id, for_type):
        for fact in self.facts.values():
            if for_type == "node" and isinstance(fact, NodePosition) and fact["node_id"] == id:
                return fact["x"], fact["y"]
            elif for_type == "candidate" and isinstance(fact, CandidatePosition) and fact["cid"] == id:
                return fact["x"], fact["y"]
        return None

    def build_signature(self, id, for_type):
        pos = self._get_position(id, for_type)
        if pos is None:
            pos = ("?", "?")

        load_counter = {}
        rem_counter = {}

        for fact in self.facts.values():
            if for_type == "candidate":
                if isinstance(fact, CandidateLoad) and fact["cid"] == id:
                    key = (fact["flower"], fact["color"])
                    load_counter[key] = load_counter.get(key, 0) + fact["qty"]

                elif isinstance(fact, CandidateRemainingNeed) and fact["cid"] == id:
                    key = (fact["pid"], fact["color"])
                    rem_counter[key] = rem_counter.get(key, 0) + fact["qty"]

            elif for_type == "node":
                if isinstance(fact, NodeLoad) and fact["node_id"] == id:
                    key = (fact["flower"], fact["color"])
                    load_counter[key] = load_counter.get(key, 0) + fact["qty"]

                elif isinstance(fact, NodeRemainingNeed) and fact["node_id"] == id:
                    key = (fact["pid"], fact["color"])
                    rem_counter[key] = rem_counter.get(key, 0) + fact["qty"]

        loads = sorted((flower, color, qty) for (flower, color), qty in load_counter.items() if qty > 0)
        remaining = sorted((pid, color, qty) for (pid, color), qty in rem_counter.items() if qty > 0)

        load_part = "LOAD[" + ";".join(f"{f}:{c}:{q}" for f, c, q in loads) + "]"
        rem_part = "REM[" + ";".join(f"{p}:{c}:{q}" for p, c, q in remaining) + "]"

        return f"POS({pos[0]},{pos[1]})|{load_part}|{rem_part}"

    def build_candidate_aggregate(self, cid):
        remaining_bouquets = 0
        remaining_pavilions = set()
        remaining_need_map = {}
        useful_carried = 0

        pavilions_by_flower = {}
        for fact in self.facts.values():
            if isinstance(fact, Pavilion):
                pavilions_by_flower.setdefault(fact["flower"], []).append(fact["pid"])

        for fact in self.facts.values():
            if isinstance(fact, CandidateRemainingNeed) and fact["cid"] == cid:
                pid = fact["pid"]
                color = fact["color"]
                qty = fact["qty"]
                remaining_bouquets += qty
                remaining_pavilions.add(pid)
                remaining_need_map[(pid, color)] = qty

        for fact in self.facts.values():
            if isinstance(fact, CandidateLoad) and fact["cid"] == cid:
                flower = fact["flower"]
                color = fact["color"]
                carried_qty = fact["qty"]

                # Safe lower-bound helper: over-counting useful carried only weakens h_load.
                for pid in pavilions_by_flower.get(flower, []):
                    required_qty = remaining_need_map.get((pid, color), 0)
                    useful_carried += min(carried_qty, required_qty)

        return remaining_bouquets, useful_carried, len(remaining_pavilions)

    ### 4################# End : Mechanical methods: IDs, signatures, aggregation ####################


    #############################  Initial facts / static knowledge  #################################

    @DefFacts()
    def initial_facts(self):
        yield Action(x=1 , y=0 , action="MOVE_RIGHT")
        yield Action(x=-1, y=0 , action="MOVE_LEFT")
        yield Action(x=0 , y=1 , action="MOVE_DOWN")
        yield Action(x=0 , y=-1, action="MOVE_UP")

        for flower in self.flowers: 
            for color in self.flower_colors[flower]:
                yield FlowerColor(flower=flower, color=color)

        yield Question(
            ident ="grid_dims", type="multi", valid=["4","5","6"], text="Select (n x n) Dims Value:"
        )

        yield Question(
            ident ="max_depth", type="number", valid=[], text="Enter Max Depth:"
        )

        yield Question(
            ident ="warehouse_pos", type="tuple", valid=[], text="Enter warehouse position by tuple shape (x, y):"
        )

        yield Question(
            ident ="robot_start_pos", type="tuple", valid=[], text="Enter robot start position by tuple shape (x, y):"
        )

        yield Question(
            ident ="pavilion_number", type="multi", valid=["2", "3", "4"], text="Enter Pavilion Number:"
        )

        yield Fact(ask='grid_dims')

        # yield Warehouse(x=self.warehouse_pos[0], y=self.warehouse_pos[1])
        # yield RobotStart(x=self.robot_start[0], y=self.robot_start[1])

        # yield InitialNeed(pid="P2", color="red", qty=2)

        # yield MaxLoad(value=0)

    ##### Note: we had to write these procedural methods(contain for, while and if loop),
    ##### because we don't need to write them as rules.

    # Ask a question, and return the answer
    def ask_user(self, id, question, type, valid):
        answer=""
        while not(self.is_of_type(answer, type, valid)):
            print(question)
            if type=="multi":
                print("Valid answers are (" + ", ".join(valid) + ")")

            answer=input()

        if id == "pavilion_number":
            for i in range(int(answer)):

                selected_flower = input(f"For pavilion {i+1}, select flower {self.flowers}:\n")
                while selected_flower not in self.flowers:
                    selected_flower = input(f"Invalid selected flower.!, please enter a valid flower {self.flowers}:\n")
                
                pavilion_pos = input(f"Enter pavilion {i+1} position by tuple shape (x, y):\nnote: do not enter a position outside the grid\n")
                while not self.is_a_tuple(pavilion_pos) or not self.in_grid(eval(pavilion_pos)):
                    pavilion_pos = input("Invalid position.!, please enter a valid position:\n")

                self.declare(Pavilion(pid=f"P{i+1}", flower=selected_flower, x=eval(pavilion_pos)[0], y=eval(pavilion_pos)[1]))
                self.declare(PavilionNeedQty(pid=f"P{i+1}", p_qty=0))

                print(f"Enter pavilion{i} needs by tuple shape (qty, \"color\") or 0 if you don't want, but at least one:")
                j = 1
                current_flower_colors = self.flower_colors[selected_flower]
                while True:
                    pavilion_need = input(f"Need {j}:\nAccepted colors {current_flower_colors}\n")

                    if j == 1 and pavilion_need == "0":
                        print("At least one need.!\n")
                        continue
                    elif pavilion_need == "0":
                        break

                    if not self.is_a_tuple(pavilion_need) \
                    or not self.is_a_number(eval(pavilion_need)[0]) \
                    or not eval(pavilion_need)[1] in current_flower_colors:
                        print("Invalid entered need.!")
                        continue

                    self.declare(InitialNeed(pid=f"P{i+1}", color=str(eval(pavilion_need)[1]), qty=int(eval(pavilion_need)[0])))

                    j += 1
                    current_flower_colors.remove(eval(pavilion_need)[1])

                self.flowers.remove(selected_flower)
        return answer

    def is_a_number(self,answer):
        try:
            int(answer)
            return True
        except:
            return False

    def is_a_tuple(self, answer):
        string = re.search(r"^\(\s*[0-9]+\s*,\s*([\"\'][\w\s\?\.]*[\"\']|[0-9]+)\s*\)$", answer)
        if string and isinstance(eval(string.group()), tuple):
            return True

        return False
    
    def in_grid(self, pos):
        for fact in self.facts.values():
            if isinstance(fact, Grid):
                if (0 <= pos[0] < fact["width"]) and (0 <= pos[1] < fact["height"]):
                    return True
                return False

    # Check that the answer has the right form
    def is_of_type(self, answer, type, valid):
        if type == "multi":
            for item in valid:
                if answer==item:
                    return True
            return False
        elif type == "number":
            return self.is_a_number(answer)
        elif type == "tuple":
            return self.is_a_tuple(answer) and self.in_grid(eval(answer))

        return len(answer)>0

    # Ask a question and assert the answer
    @Rule(
        Question(ident=MATCH.id, text=MATCH.text, valid=MATCH.valid, type=MATCH.type),
        NOT(Answer(ident=MATCH.id)),
        AS.ask << Fact(ask=MATCH.id),
        salience=1200
    )
    def ask_question_by_id(self, ask, id, text, valid, type):
        self.retract(ask)
        answer=self.ask_user(id, text, type, valid)
        self.declare(Answer(ident=id, text=answer))

    @Rule(Answer(ident=L('grid_dims'), text=MATCH.text), salience=1200)
    def answer_grid_dims(self, text):
        dim_value = int(text)
        self.declare(Grid(width=dim_value, height=dim_value))
        self.declare(Fact(ask='max_depth'))

    @Rule(Answer(ident=L('max_depth'), text=MATCH.text), salience=1200)
    def answer_max_depth(self, text):
        max_depth = int(text)
        self.max_generated_nodes = max_depth
        self.declare(Fact(ask='warehouse_pos'))

    @Rule(Answer(ident=L('warehouse_pos'), text=MATCH.text), salience=1200)
    def answer_warehouse_pos(self, text):
        warehouse_pos = eval(text)
        self.declare(Warehouse(x=warehouse_pos[0], y=warehouse_pos[1]))
        self.declare(Fact(ask='robot_start_pos'))

    @Rule(Answer(ident=L('robot_start_pos'), text=MATCH.text), salience=1200)
    def answer_robot_start_pos(self, text):
        robot_start_pos = eval(text)
        self.declare(RobotStart(x=robot_start_pos[0], y=robot_start_pos[1]))
        self.declare(NodePosition(node_id="N0", x=robot_start_pos[0], y=robot_start_pos[1]))
        self.declare(Fact(ask='pavilion_number'))

    @Rule(Answer(ident=L('pavilion_number'), text=MATCH.text), salience=1200)
    def answer_pavilion_number(self, text):
        self.declare(SearchNode(node_id="N0",
            g=0, h=0, f=0, parent="NONE", action="START", depth=0,
            order=0, load_total=0
        ))
        self.declare(OpenNode(node_id="N0"))
        self.declare(NodeActionDescription(node_id="N0", text="Start at the initial robot position"))
        print("1111111111111111111111111111")

    # Static knowledge validation and initial remaining needs
    @Rule(
        Pavilion(pid=MATCH.pid, flower=MATCH.flower),
        InitialNeed(pid=MATCH.pid, color=MATCH.color),
        NOT(FlowerColor(flower=MATCH.flower, color=MATCH.color)),
        salience=1000
    )
    def invalid_initial_need_color(self, pid, flower, color):
        self.declare(
            InvalidKnowledge(reason="INVALID_INITIAL_NEED_COLOR", detail=f"{pid}:{flower}:{color}")
        )
        print("1")

    @Rule(Pavilion(pid=MATCH.pid, x=MATCH.x, y=MATCH.y),
        Grid(width=MATCH.xg, height=MATCH.yg),
        TEST(lambda x, y, xg, yg: not (0 <= x < xg and 0 <= y < yg)), 
        salience=1000
    )
    def invalid_pavilion_position(self, pid, x, y):
        self.declare(
            InvalidKnowledge(reason="PAVILION_OUTSIDE_GRID", detail=f"{pid}:({x},{y})")
        )
        print("2")

    @Rule(Warehouse(x=MATCH.x, y=MATCH.y),
        Grid(width=MATCH.xg, height=MATCH.yg),
        TEST(lambda x, y, xg, yg: not (0 <= x < xg and 0 <= y < yg)),
        salience=1000
    )
    def invalid_warehouse_position(self, x, y):
        self.declare(
            InvalidKnowledge(reason="WAREHOUSE_OUTSIDE_GRID", detail=f"({x},{y})")
        )
        print("3")

    @Rule(RobotStart(x=MATCH.x, y=MATCH.y),
        Grid(width=MATCH.xg, height=MATCH.yg),
        TEST(lambda x, y, xg, yg: not (0 <= x < xg and 0 <= y < yg)),
        salience=1000)
    def invalid_robot_start_position(self, x, y):
        self.declare(
            InvalidKnowledge(reason="ROBOT_START_OUTSIDE_GRID", detail=f"({x},{y})")
        )
        print("4")

    @Rule(
        InitialNeed(pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty),
        AS.p_qty_fact << PavilionNeedQty(pid=MATCH.pid, p_qty=MATCH.p_qty),
        NOT(NodeRemainingNeed(node_id="N0", pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty)),
        NOT(InvalidKnowledge()),
        salience=950
    )
    def initial_remaining_need(self, p_qty_fact, p_qty, pid, color, qty):
        self.modify(p_qty_fact, p_qty=(p_qty + qty))
        self.declare(NodeRemainingNeed(node_id="N0", pid=pid, color=color, qty=qty))
        print("5")

    @Rule(
        AS.p_qty_fact << PavilionNeedQty(pid=MATCH.pid1, p_qty=MATCH.p_qty1),
        PavilionNeedQty(pid=MATCH.pid2, p_qty=MATCH.p_qty2),
        TEST(lambda pid1, pid2, p_qty1, p_qty2: pid1 != pid2 and p_qty1 < p_qty2),
        salience=930
    )
    def retract_not_maximal_pavilion_need_qty(self, p_qty_fact):
        self.retract(p_qty_fact)
        print("6")

    @Rule(
        PavilionNeedQty(pid=MATCH.pid, p_qty=MATCH.p_qty), NOT(MaxLoad()), salience=920
    )
    def set_max_load_value(self, p_qty):
        self.declare(MaxLoad(value=p_qty))
        print("7")

    # Cleanup PavilionNeedQty Facts after setting value to MaxLoad.
    @Rule(
        AS.p_qty_fact << PavilionNeedQty(), salience=910
    )
    def cleanup_pavilion_need_qty(self, p_qty_fact):
        self.retract(p_qty_fact)
        print("8")

    @Rule(SearchNode(node_id=MATCH.node_id, g=MATCH.g),
        NodePosition(node_id=MATCH.node_id),
        NOT(NodeStateSignature(node_id=MATCH.node_id)), 
        salience=900
    )
    def build_node_signature_rule(self, node_id, g):
        sig = self.build_signature(node_id, for_type="node")
        self.declare(NodeStateSignature(node_id=node_id, sig=sig))
        print("9")

    @Rule(SearchNode(node_id=MATCH.node_id, g=MATCH.g),
        NodeStateSignature(node_id=MATCH.node_id, sig=MATCH.sig),
        NOT(BestStateCost(sig=MATCH.sig)),
        salience=880
    )
    def register_initial_best_state_cost(self, node_id, sig, g):
        self.declare(BestStateCost(sig=sig, g=g, node_id=node_id))
        print("10")

    ################################     A* Open node comparison    ################ #################

    @Rule(AS.nb << NotBest(node_id=MATCH.node_id,better=MATCH.better),
        NOT(OpenNode(node_id=MATCH.node_id)),
        salience=800
    )
    def cleanup_not_best_if_node_closed(self, nb):
        self.retract(nb)
        print("11")

    @Rule(AS.nb << NotBest(node_id=MATCH.node_id, better=MATCH.better),
        NOT(OpenNode(node_id=MATCH.better)),
        salience=800
    )
    def cleanup_not_best_if_better_closed(self, nb):
        self.retract(nb)
        print("12")

    # @Rule(AS.dn << DominatedNode(node_id=MATCH.old_node_id, new_node_id=MATCH.new_node_id),
    #     ClosedNode(node_id=MATCH.new_node_id),
    #     AS.open_node << OpenNode(node_id=MATCH.old_node_id),
    #     salience=780
    # )
    # def cleanup_dominated_if_better_closed(self, open_node, old_node_id):
    #     # self.retract(bsc)
    #     self.retract(open_node)
    #     self.declare(ClosedNode(node_id=old_node_id))
    #     self.declare(ExpandedNode(node_id=old_node_id))

    @Rule(
        OpenNode(node_id=MATCH.n1),
        SearchNode(node_id=MATCH.n1, f=MATCH.f1),
        NOT(DominatedNode(node_id=MATCH.n1)),
        OpenNode(node_id=MATCH.n2), SearchNode(node_id=MATCH.n2, f=MATCH.f2),
        NOT(DominatedNode(node_id=MATCH.n2)),
        TEST(lambda n1, n2, f1, f2: n1 != n2 and f1 > f2),
        NOT(NotBest(node_id=MATCH.n1, better=MATCH.n2)),
        salience=750
    )
    def mark_not_best_by_f(self, n1, n2):
        self.declare(NotBest(node_id=n1, better=n2))
        print("13")

    @Rule(
        OpenNode(node_id=MATCH.n1), SearchNode(node_id=MATCH.n1, f=MATCH.f1, h=MATCH.h1),
        NOT(DominatedNode(node_id=MATCH.n1)),
        OpenNode(node_id=MATCH.n2), SearchNode(node_id=MATCH.n2, f=MATCH.f2, h=MATCH.h2),
        NOT(DominatedNode(node_id=MATCH.n2)),
        TEST(lambda n1, n2, f1, f2, h1, h2: n1 != n2 and f1 == f2 and h1 > h2),
        NOT(NotBest(node_id=MATCH.n1, better=MATCH.n2)),
        salience=750
    )
    def mark_not_best_by_h_tie(self, n1, n2, f1, f2, h1, h2):
        self.declare(NotBest(node_id=n1, better=n2))
        print(f"n1-f1-h2: {n1}-{f1}-{h1}   n2-f2-h2: {n2}-{f2}-{h2}")
        print("14")

    @Rule(
        OpenNode(node_id=MATCH.n1), SearchNode(node_id=MATCH.n1, f=MATCH.f1,
                                                h=MATCH.h1, order=MATCH.o1),
        NOT(DominatedNode(node_id=MATCH.n1)),
        OpenNode(node_id=MATCH.n2), SearchNode(node_id=MATCH.n2, f=MATCH.f2, h=MATCH.h2, order=MATCH.o2),
        NOT(DominatedNode(node_id=MATCH.n2)),
        TEST(lambda n1, n2, f1, f2, h1, h2, o1, o2: n1 != n2 and f1 == f2 and h1 == h2 and o1 > o2),
        NOT(NotBest(node_id=MATCH.n1, better=MATCH.n2)),
        salience=750
    )
    def mark_not_best_by_order_tie(self, n1, n2, f1, f2, h1, h2, o1, o2):
        self.declare(NotBest(node_id=n1, better=n2))
        print(f"n1-f1-h2-o1: {n1}-{f1}-{h1}-{o1}   n2-f2-h2-o1: {n2}-{f2}-{h2}-{o2}")
        print("15")


    # @Rule(
    #     AS.not_best << NotBest(node_id=MATCH.n1, better=MATCH.n2),
    #     NotBest(node_id=MATCH.n2, better=MATCH.n3),
    #     TEST(lambda n1, n2, n3: n1 != n2 and n2 != n3 and n1 != n3),
    #     salience=755
    # )
    # def tt(self, not_best, n3):
    #     self.modify(not_best, better=n3)


    @Rule(AS.open_fact << OpenNode(node_id=MATCH.node_id),
        SearchNode(
            node_id=MATCH.node_id, g=MATCH.g, h=MATCH.h, f=MATCH.f, depth=MATCH.depth, order=MATCH.order
        ),
        NOT(NotBest(node_id=MATCH.node_id)),
        NOT(DominatedNode(node_id=MATCH.node_id)),
        NOT(CandidateNode()), ###############################################
        NOT(CandidateAccepted()), ##############################
        NOT(CandidateRejected()), ######33###############
        NOT(ActiveNode()),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        salience=700
    )
    def select_best_open_node(self, open_fact, node_id, g, h, f, depth, order):
        self.retract(open_fact) # سنمسح العقدة المفتوحة الحالية لأنها ستتحول الى عقدة نشطة
        self.declare(ActiveNode(node_id=node_id))
        print(f"[A* SELECT] {node_id} (g={g}, h={h}, f={f}, depth={depth}, order={order})")

    @Rule(NOT(OpenNode()),
        NOT(ActiveNode()),
        NOT(CandidateNode()),
        NOT(CandidateAccepted()),
        NOT(CandidateRejected()),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        NOT(NoSolution()),
        salience=100)
    def no_solution_found(self):
        self.declare(NoSolution(reason="OPEN_LIST_EMPTY"))
        print("[NO SOLUTION] Open list is empty.")


    ################################    Goal detection   #######################################

    @Rule(
        AS.active_fact << ActiveNode(node_id=MATCH.node_id),
        NOT(NodeLoad(node_id=MATCH.node_id)),
        NOT(NodeRemainingNeed(node_id=MATCH.node_id)),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        salience=650
    )
    def detect_goal_state(self, active_fact, node_id):
        self.declare(GoalFound(node_id=node_id))
        self.retract(active_fact)
        print(f"[GOAL FOUND] {node_id}")

    @Rule(
        AS.active_fact << ActiveNode(node_id=MATCH.node_id),
        SearchNode(node_id=MATCH.node_id, g=MATCH.g),
        NodeStateSignature(node_id=MATCH.node_id, sig=MATCH.sig),
        BestStateCost(sig=MATCH.sig, g=MATCH.best_g, node_id=MATCH.new_node_id),
        TEST(lambda g, best_g: g > best_g),
        salience=680
    )
    def skip_dominated_active_node(self, active_fact, node_id, new_node_id):
        self.retract(active_fact)
        self.declare(ClosedNode(node_id=node_id))
        self.declare(DominatedNode(node_id=node_id, new_node_id=new_node_id))
        print(f"[SKIP DOMINATED] {node_id}")


    #####################    Movement successor generation #####################

    @Rule(ActiveNode(node_id=MATCH.parent),
        SearchNode(node_id=MATCH.parent, g=MATCH.g, depth=MATCH.depth, load_total=MATCH.load_total),
        NodePosition(node_id=MATCH.parent, x=MATCH.x, y=MATCH.y),
        Action(x=MATCH.ax, y=MATCH.ay, action=MATCH.action),
        Grid(width=MATCH.gx, height=MATCH.gy),
        TEST(lambda x, y, gx, gy, ax, ay: 0 <= x + ax < gx and 0 <= y + ay < gy),
        NOT(MoveGenerated(parent=MATCH.parent, action=MATCH.action)),
        NOT(LoadableNeed(parent=MATCH.parent)),
        NOT(UnloadableItem(parent=MATCH.parent)),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        salience=550
    )
    def generate_movement_candidate(self, parent, g, depth, load_total, x, y,ax, ay, action):
        child = self.next_node_id()
        new_order = self.next_order()

        nx = x + ax
        ny = y + ay

        self.declare(MoveGenerated(parent=parent, x=nx, y=ny, action=action))
        self.declare(CandidateNode(cid=child, parent=parent,
            action=action, g=g + 1,
            depth=depth + 1,
            order=new_order,
            load_total=load_total)
        )
        self.declare(CandidatePosition(cid=child, x=nx, y=ny))
        self.declare(NodeActionDescription(node_id=child, text=f"Move {action} to ({nx},{ny})"))
        print(f"[GEN MOVE] {parent} --{action}--> {child} at position ({nx, ny})")

    @Rule(CandidateNode(cid=MATCH.cid, parent=MATCH.parent),
        MoveGenerated(parent=MATCH.parent), # تم اضافة هذا الشرط للتفريق ما بين نسخ التحريك ونسخ التحميل الوتفريغ عندما يكون الروبوت عند المستودع او الجناح
        NodeLoad(node_id=MATCH.parent, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty),
        NOT(CandidateLoad(cid=MATCH.cid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty)),
        salience=530
    )
    def copy_load_to_candidate(self, cid, lid, flower, color, qty):
        self.declare(CandidateLoad(cid=cid, lid=lid, flower=flower, color=color, qty=qty))

    @Rule(
        CandidateNode(cid=MATCH.cid, parent=MATCH.parent),
        MoveGenerated(parent=MATCH.parent), # تم اضافة هذا الشرط للتفريق ما بين نسخ التحريك ونسخ التحميل الوتفريغ عندما يكون الروبوت عند المستودع او الجناح
        NodeRemainingNeed(node_id=MATCH.parent, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty),
        NOT(CandidateRemainingNeed(cid=MATCH.cid, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty)),
        salience=530
    )
    def copy_remaining_need_to_candidate(self, cid, pid, color, qty):
        self.declare(CandidateRemainingNeed(cid=cid, pid=pid, color=color, qty=qty))

    @Rule(CandidatePosition(cid=MATCH.cid, x=MATCH.x, y=MATCH.y),
        Grid(width=MATCH.xg, height=MATCH.yg),
        TEST(lambda x, y, xg, yg: not (0 <= x < xg and 0 <= y < yg)),
        NOT(CandidateRejected(cid=MATCH.cid)), salience=540
    )
    def reject_candidate_outside_grid(self, cid, x, y):
        self.declare(CandidateRejected(cid=cid, reason="OUTSIDE_GRID"))


    ############## Loading rules: only when robot is empty at warehouse ################

    @Rule(
        ActiveNode(node_id=MATCH.parent),
        SearchNode(node_id=MATCH.parent, load_total=L(0)),
        NodePosition(node_id=MATCH.parent, x=MATCH.x, y=MATCH.y),
        Warehouse(x=MATCH.x, y=MATCH.y),
        NodeRemainingNeed(node_id=MATCH.parent, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty),
        Pavilion(pid=MATCH.pid, flower=MATCH.flower),
        NOT(LoadableNeed(parent=MATCH.parent, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty)),
        NOT(GoalFound()),
        # NOT(NodeLoad(node_id=MATCH.parent)), ##############################################
        NOT(InvalidKnowledge()),
        salience=600
    )
    def derive_loadable_need(self, parent, pid, flower, color, qty):
        order = self.next_order()
        self.declare(LoadableNeed(parent=parent, pid=pid, flower=flower, color=color, qty=qty, order=order))

    @Rule(LoadableNeed(
            parent=MATCH.parent,
            pid=MATCH.pid,
            flower=MATCH.flower,
            color=MATCH.color,
            qty=MATCH.qty,
            order=MATCH.order
        ),
        MaxLoad(value=MATCH.max_load),
        TEST(lambda qty, max_load: qty <= max_load),
        NOT(LoadPlan(
            parent=MATCH.parent,
            mode="SAME_FLOWER",
            flower=MATCH.flower,
            color="ANY", pid=MATCH.pid,
            last_order=MATCH.order)
        ),
        salience=590
    )
    def seed_same_flower_load_plan(self, parent, pid, flower, color, qty, order):
        lpid = self.next_load_plan_id()
        # self.declare(LoadPlanGenerated(parent=parent, mode="SAME_FLOWER", flower=flower, color="ANY", pid=pid, order=order))
        self.declare(LoadPlan(lpid=lpid, parent=parent, mode="SAME_FLOWER", flower=flower, color="ANY", total=qty, last_order=order))
        self.declare(LoadPlanItem(lpid=lpid, pid=pid, flower=flower, color=color, qty=qty, order=order))

    @Rule(
        LoadableNeed(parent=MATCH.parent, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty, order=MATCH.order),
        MaxLoad(value=MATCH.max_load),
        TEST(lambda qty, max_load: qty <= max_load),
        NOT(LoadPlan(
            parent=MATCH.parent,
            mode="SAME_COLOR",
            flower="ANY",
            color=MATCH.color,
            pid=MATCH.pid, last_order=MATCH.order)
        ),
        salience=590
    )
    def seed_same_color_load_plan(self, parent, pid, flower, color, qty, order):
        lpid = self.next_load_plan_id()
        # self.declare(LoadPlanGenerated(parent=parent, mode="SAME_COLOR", flower="ANY", color=color, pid=pid, order=order))
        self.declare(LoadPlan(lpid=lpid, parent=parent, mode="SAME_COLOR", flower="ANY", color=color, total=qty, last_order=order))
        self.declare(LoadPlanItem(lpid=lpid, pid=pid, flower=flower, color=color, qty=qty, order=order))

    @Rule(LoadPlan(lpid=MATCH.old_lpid,
            parent=MATCH.parent,
            mode="SAME_FLOWER",
            flower=MATCH.flower,
            color="ANY", total=MATCH.total,
            last_order=MATCH.last_order
        ),
        LoadableNeed(parent=MATCH.parent,
            pid=MATCH.pid,
            flower=MATCH.flower,
            color=MATCH.color,
            qty=MATCH.qty,
            order=MATCH.order),
        MaxLoad(value=MATCH.max_load),
        TEST(lambda order, last_order: order > last_order),
        TEST(lambda total, qty, max_load: total + qty <= max_load),
        NOT(LoadPlanItem(lpid=MATCH.old_lpid, pid=MATCH.pid, color=MATCH.color)),
        salience=585
    )
    def extend_same_flower_load_plan(self, old_lpid, parent, flower, color, total, pid, qty, order):
        new_lpid = self.next_load_plan_id()
        self.declare(LoadPlan(lpid=new_lpid, parent=parent, mode="SAME_FLOWER", flower=flower, color="ANY", total=total + qty, last_order=order))
        self.declare(LoadPlanDerived(new_lpid=new_lpid, old_lpid=old_lpid))
        self.declare(LoadPlanItem(lpid=new_lpid, pid=pid, flower=flower, color=color, qty=qty, order=order))

    @Rule(
        LoadPlan(lpid=MATCH.old_lpid, parent=MATCH.parent, mode="SAME_COLOR", flower="ANY", color=MATCH.color, total=MATCH.total, last_order=MATCH.last_order),
        LoadableNeed(parent=MATCH.parent, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty, order=MATCH.order),
        MaxLoad(value=MATCH.max_load),
        TEST(lambda order, last_order: order > last_order),
        TEST(lambda total, qty, max_load: total + qty <= max_load),
        NOT(LoadPlanItem(lpid=MATCH.old_lpid, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color)),
        salience=585
    )
    def extend_same_color_load_plan(self, old_lpid, parent, flower, color, total, pid, qty, order):
        new_lpid = self.next_load_plan_id()
        self.declare(LoadPlan(lpid=new_lpid, parent=parent, mode="SAME_COLOR", flower="ANY", color=color, total=total + qty, last_order=order))
        self.declare(LoadPlanDerived(new_lpid=new_lpid, old_lpid=old_lpid))
        self.declare(LoadPlanItem(lpid=new_lpid, pid=pid, flower=flower, color=color, qty=qty, order=order))

    @Rule(
        LoadPlanDerived(new_lpid=MATCH.new_lpid, old_lpid=MATCH.old_lpid),
        LoadPlan(lpid=MATCH.new_lpid, parent=MATCH.parent), #########################################
        NOT(ClosedNode(node_id=MATCH.parent)), ############
        LoadPlanItem(lpid=MATCH.old_lpid, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty, order=MATCH.order),
        NOT(LoadPlanItem(lpid=MATCH.new_lpid, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty, order=MATCH.order)),
        salience=584
    )
    def copy_load_plan_item(self, new_lpid, pid, flower, color, qty, order):
        self.declare(LoadPlanItem(lpid=new_lpid, pid=pid, flower=flower, color=color, qty=qty, order=order))

    # @Rule(LoadPlan(lpid=MATCH.lpid), LoadPlanItem(lpid=MATCH.lpid), NOT(LoadPlanReady(lpid=MATCH.lpid)), salience=570)
    # def mark_load_plan_ready(self, lpid):
    #     self.declare(LoadPlanReady(lpid=lpid))

    @Rule(
        ActiveNode(node_id=MATCH.parent),
        SearchNode(node_id=MATCH.parent, g=MATCH.g, depth=MATCH.depth, load_total=L(0)),
        NodePosition(node_id=MATCH.parent, x=MATCH.x, y=MATCH.y),
        Warehouse(x=MATCH.x, y=MATCH.y),
        # LoadPlanReady     (lpid=MATCH.lpid),
        LoadPlan(lpid=MATCH.lpid, parent=MATCH.parent, total=MATCH.plan_total),
        NOT(NotMaximalLoadPlan(lpid=MATCH.lpid)),
        NOT(LoadCandidateGenerated(lpid=MATCH.lpid)),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        salience=540
    )
    def generate_load_candidate(self, parent, g, depth, x, y, lpid, plan_total):
        child = self.next_node_id()
        new_order = self.next_order()

        self.declare(LoadCandidateGenerated(lpid=lpid))
        self.declare(
            CandidateNode(cid=child, parent=parent, action=f"LOAD:{lpid}",
            g=g + 1, depth=depth + 1, order=new_order, load_total=plan_total)
        )
        self.declare(CandidatePosition(cid=child, x=x, y=y))
        self.declare(LoadCandidateLink(cid=child, lpid=lpid))
        self.declare(NodeActionDescription(node_id=child, text=f"Load bouquets according to plan {lpid}"))

    @Rule(LoadCandidateLink(cid=MATCH.cid, lpid=MATCH.lpid),
        CandidateNode(cid=MATCH.cid, parent=MATCH.parent),
        NodeRemainingNeed(node_id=MATCH.parent, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty),
        NOT(CandidateRemainingNeed(cid=MATCH.cid, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty)),
        salience=525
    )
    def copy_remaining_need_to_load_candidate(self, cid, pid, color, qty):
        self.declare(CandidateRemainingNeed(cid=cid, pid=pid, color=color, qty=qty))

    @Rule(LoadCandidateLink(cid=MATCH.cid, lpid=MATCH.lpid),
        CandidateNode(cid=MATCH.cid),
        LoadPlanItem(lpid=MATCH.lpid, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty, order=MATCH.order),
        NOT(CandidateLoad(cid=MATCH.cid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty)),
        salience=525
    )
    def add_load_plan_item_to_candidate(self, cid, flower, color, qty, order):
        lid = f"LOADITEM_{order}"
        self.declare(CandidateLoad(cid=cid, lid=lid, flower=flower, color=color, qty=qty))
        self.declare(NodeActionItem(node_id=cid, kind="LOAD", flower=flower, color=color, qty=qty, pid="WAREHOUSE"))

    
    ################# Unloading rules  #########2########3

    @Rule(
        ActiveNode(node_id=MATCH.parent),
        NodePosition(node_id=MATCH.parent, x=MATCH.x, y=MATCH.y),
        Pavilion(pid=MATCH.pid, flower=MATCH.flower, x=MATCH.x, y=MATCH.y),
        NodeLoad(node_id=MATCH.parent,
            lid=MATCH.lid,
            flower=MATCH.flower,
            color=MATCH.color,
            qty=MATCH.carried_qty
        ),
        NodeRemainingNeed(node_id=MATCH.parent, pid=MATCH.pid, color=MATCH.color, qty=MATCH.required_qty),
        TEST(lambda carried_qty, required_qty: carried_qty >= required_qty),
        NOT(UnloadableItem(parent=MATCH.parent, pid=MATCH.pid, lid=MATCH.lid, color=MATCH.color)),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        salience=600
    )
    def derive_unloadable_item(self, parent, pid, lid, flower, color, carried_qty, required_qty):
        order = self.next_order()
        self.declare(
            UnloadableItem(parent=parent,
                pid=pid, lid=lid, flower=flower, color=color,
                carried_qty=carried_qty, required_qty=required_qty, order=order)
            )

    @Rule(
        UnloadableItem(
            parent=MATCH.parent,
            pid=MATCH.pid,
            lid=MATCH.lid,
            flower=MATCH.flower,
            color=MATCH.color,
            carried_qty=MATCH.carried_qty,
            required_qty=MATCH.required_qty,
            order=MATCH.order
        ),
        NOT(UnloadPlanItem(pid=MATCH.pid, lid=MATCH.lid, color=MATCH.color)),
        salience=590
    )
    def seed_unload_plan(self, parent, pid, lid, flower, color, carried_qty, required_qty, order):
        upid = self.next_unload_plan_id()
        self.declare(UnloadPlan(upid=upid, parent=parent, pid=pid, total_delivered=required_qty, last_order=order))
        self.declare(
            UnloadPlanItem(upid=upid,
                pid=pid,
                lid=lid, flower=flower, 
                color=color,
                delivered_qty=required_qty,
                carried_qty=carried_qty, order=order))

    @Rule(
        UnloadPlan(upid=MATCH.old_upid, parent=MATCH.parent, pid=MATCH.pid,
                    total_delivered=MATCH.total_delivered, last_order=MATCH.last_order),
        UnloadableItem(parent=MATCH.parent, pid=MATCH.pid, lid=MATCH.lid, flower=MATCH.flower,
                    color=MATCH.color, carried_qty=MATCH.carried_qty, required_qty=MATCH.required_qty, order=MATCH.order),
        TEST(lambda order, last_order: order > last_order),
        NOT(UnloadPlanItem(upid=MATCH.old_upid, lid=MATCH.lid, color=MATCH.color)),
        salience=585
    )
    def extend_unload_plan(self, old_upid, parent, pid, total_delivered, lid, flower, color, carried_qty, required_qty, order):
        new_upid = self.next_unload_plan_id()
        self.declare(UnloadPlan(upid=new_upid, parent=parent, pid=pid,
                                total_delivered=total_delivered + required_qty, last_order=order))
        self.declare(UnloadPlanDerived(new_upid=new_upid, old_upid=old_upid))
        self.declare(UnloadPlanItem(
            upid=new_upid,
            pid=pid, lid=lid,
            flower=flower,
            color=color,
            delivered_qty=required_qty,
            carried_qty=carried_qty,
            order=order)
        )

    @Rule(
        UnloadPlanDerived(new_upid=MATCH.new_upid, old_upid=MATCH.old_upid),
        UnloadPlan(upid=MATCH.new_upid, parent=MATCH.parent), ################################
        NOT(ClosedNode(node_id=MATCH.parent)), ######################################
        UnloadPlanItem(
            upid=MATCH.old_upid,
            pid=MATCH.pid,
            lid=MATCH.lid,
            flower=MATCH.flower,
            color=MATCH.color,
            delivered_qty=MATCH.delivered_qty,
            carried_qty=MATCH.carried_qty,
            order=MATCH.order
        ),
        NOT(UnloadPlanItem(upid=MATCH.new_upid, lid=MATCH.lid, color=MATCH.color)),
        salience=584
    )
    def copy_unload_plan_item(self, new_upid, pid, lid, flower, color, delivered_qty, carried_qty, order):
        self.declare(
            UnloadPlanItem(
                upid=new_upid,
                pid=pid,
                lid=lid,
                flower=flower,
                color=color,
                delivered_qty=delivered_qty,
                carried_qty=carried_qty,
                order=order
            )
        )

    # @Rule(UnloadPlan(upid=MATCH.upid),
    #     UnloadPlanItem(upid=MATCH.upid),
    #     NOT(UnloadPlanReady(upid=MATCH.upid)),
    #     salience=570)
    # def mark_unload_plan_ready(self, upid):
    #     self.declare(UnloadPlanReady(upid=upid))

    @Rule(
        ActiveNode(node_id=MATCH.parent),
        SearchNode(node_id=MATCH.parent, g=MATCH.g, depth=MATCH.depth, load_total=MATCH.parent_load_total),
        NodePosition(node_id=MATCH.parent, x=MATCH.x, y=MATCH.y),
        Pavilion(pid=MATCH.pid, x=MATCH.x, y=MATCH.y),
        # UnloadPlanReady(upid=MATCH.upid),
        UnloadPlan(upid=MATCH.upid, parent=MATCH.parent, pid=MATCH.pid, total_delivered=MATCH.total_delivered),
        NOT(NotMaximalUnloadPlan(upid=MATCH.upid)),
        NOT(UnloadCandidateGenerated(upid=MATCH.upid)),
        NOT(GoalFound()),
        NOT(InvalidKnowledge()),
        salience=540
    )
    def generate_unload_candidate(self, parent, g, depth, parent_load_total, x, y, pid, upid, total_delivered):
        child = self.next_node_id()
        new_order = self.next_order()
        self.declare(UnloadCandidateGenerated(upid=upid))
        self.declare(CandidateNode(
            cid=child, parent=parent, action=f"UNLOAD:{upid}:{pid}", g=g + 1, 
            depth=depth + 1, order=new_order, load_total=parent_load_total - total_delivered
        ))
        self.declare(CandidatePosition(cid=child, x=x, y=y))
        self.declare(UnloadCandidateLink(cid=child, upid=upid))
        self.declare(NodeActionDescription(node_id=child, text=f"Unload bouquets at pavilion {pid} using plan {upid}"))

    @Rule(
        UnloadCandidateLink(cid=MATCH.cid, upid=MATCH.upid),
        CandidateNode(cid=MATCH.cid, parent=MATCH.parent),
        NodeRemainingNeed(node_id=MATCH.parent, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty),
        NOT(UnloadPlanItem(upid=MATCH.upid, pid=MATCH.pid, color=MATCH.color)),
        NOT(CandidateRemainingNeed(cid=MATCH.cid, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty)),
        salience=525
    )
    def copy_not_delivered_need_to_unload_candidate(self, cid, pid, color, qty):
        self.declare(CandidateRemainingNeed(cid=cid, pid=pid, color=color, qty=qty))

    @Rule(
        UnloadCandidateLink(cid=MATCH.cid, upid=MATCH.upid),
        CandidateNode(cid=MATCH.cid, parent=MATCH.parent),
        NodeLoad(node_id=MATCH.parent, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty),
        NOT(UnloadPlanItem(upid=MATCH.upid, lid=MATCH.lid, color=MATCH.color)),
        NOT(CandidateLoad(cid=MATCH.cid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty)),
        salience=525
    )
    def copy_not_delivered_load_to_unload_candidate(self, cid, lid, flower, color, qty):
        self.declare(CandidateLoad(cid=cid, lid=lid, flower=flower, color=color, qty=qty))

    @Rule(
        UnloadCandidateLink(cid=MATCH.cid, upid=MATCH.upid),
        UnloadPlanItem(upid=MATCH.upid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, carried_qty=MATCH.carried_qty, delivered_qty=MATCH.delivered_qty),
        TEST(lambda carried_qty, delivered_qty: carried_qty > delivered_qty),
        NOT(CandidateLoad(cid=MATCH.cid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color)),
        salience=525
    )
    def keep_remaining_part_of_unloaded_load(self, cid, lid, flower, color, carried_qty, delivered_qty):
        self.declare(CandidateLoad(cid=cid, lid=lid, flower=flower, color=color, qty=carried_qty - delivered_qty))

    @Rule(
        UnloadCandidateLink(cid=MATCH.cid, upid=MATCH.upid),
        UnloadPlanItem(upid=MATCH.upid, pid=MATCH.pid, flower=MATCH.flower, color=MATCH.color, delivered_qty=MATCH.qty),
        NOT(NodeActionItem(node_id=MATCH.cid, kind="UNLOAD", flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty, pid=MATCH.pid)),
        salience=524
    )
    def add_unload_action_item(self, cid, pid, flower, color, qty):
        self.declare(NodeActionItem(node_id=cid, kind="UNLOAD", flower=flower, color=color, qty=qty, pid=pid))

    
    ##################      Heuristic calculation for candidates ##############################

    @Rule(CandidateNode(cid=MATCH.cid, load_total=L(0)),
        CandidatePosition(cid=MATCH.cid, x=MATCH.x, y=MATCH.y),
        Warehouse(x=MATCH.wx, y=MATCH.wy),
        CandidateRemainingNeed(cid=MATCH.cid, pid=MATCH.pid),
        Pavilion(pid=MATCH.pid, x=MATCH.px, y=MATCH.py),
        # Distance(x1=MATCH.x, y1=MATCH.y, x2=MATCH.wx, y2=MATCH.wy, d=MATCH.d1),
        # Distance(x1=MATCH.wx, y1=MATCH.wy, x2=MATCH.px, y2=MATCH.py, d=MATCH.d2),
        NOT(CandidateMoveOption(cid=MATCH.cid, target=MATCH.pid, reason="EMPTY_TO_WAREHOUSE_THEN_PAVILION")),
        salience=470
    )
    def hmove_empty_robot_option(self, cid, pid, x, y, wx, wy, px, py):
        d1=abs(x - wx) + abs(y - wy)
        d2=abs(wx - px) + abs(wy - py)
        self.declare(CandidateMoveOption(cid=cid, target=pid, value=(5*d1) + (d2), reason="EMPTY_TO_WAREHOUSE_THEN_PAVILION"))

    @Rule(
        CandidateNode(cid=MATCH.cid),
        CandidatePosition(cid=MATCH.cid, x=MATCH.x, y=MATCH.y),
        CandidateLoad(cid=MATCH.cid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.carried_qty),
        CandidateRemainingNeed(cid=MATCH.cid, pid=MATCH.pid, color=MATCH.color, qty=MATCH.required_qty),
        Pavilion(pid=MATCH.pid, flower=MATCH.flower, x=MATCH.px, y=MATCH.py),
        # Distance(x1=MATCH.x, y1=MATCH.y, x2=MATCH.px, y2=MATCH.py, d=MATCH.d),
        TEST(lambda carried_qty, required_qty: carried_qty >= required_qty), ###############################################################
        NOT(CandidateMoveOption(cid=MATCH.cid, target=MATCH.pid, reason="CARRYING_TO_DELIVERABLE_PAVILION")),
        salience=470
    )
    def hmove_loaded_robot_option(self, cid, pid, x, y, px, py):
        d=abs(x - px) + abs(y - py)

        self.declare(CandidateMoveOption(cid=cid, target=pid, value=d, reason="CARRYING_TO_DELIVERABLE_PAVILION"))############################

    @Rule(
        CandidateMoveOption(cid=MATCH.cid, target=MATCH.t1, value=MATCH.v1),
        CandidateMoveOption(cid=MATCH.cid, target=MATCH.t2, value=MATCH.v2),
        TEST(lambda t1, t2, v1, v2: t1 != t2 and v1 > v2),
        NOT(NotBestMoveOption(cid=MATCH.cid, target=MATCH.t1, better=MATCH.t2)),
        salience=465
    )
    def mark_not_best_hmove_option(self, cid, t1, t2):
        self.declare(NotBestMoveOption(cid=cid, target=t1, better=t2))

    @Rule(
        CandidateMoveOption(cid=MATCH.cid, target=MATCH.target, value=MATCH.value),
        NOT(NotBestMoveOption(cid=MATCH.cid, target=MATCH.target)),
        NOT(CandidateHeuristicPart(cid=MATCH.cid, name="H_MOVE")),
        salience=460
    )
    def assert_hmove_part(self, cid, value):
        self.declare(CandidateHeuristicPart(cid=cid, name="H_MOVE", value=value))

    @Rule(
        CandidateNode(cid=MATCH.cid),
        CandidatePosition(cid=MATCH.cid),
        NOT(CandidateAggregate(cid=MATCH.cid)),
        salience=455
    )
    def build_candidate_aggregate_rule(self, cid):
        rb, uc, rp = self.build_candidate_aggregate(cid)
        self.declare(CandidateAggregate(cid=cid, remaining_bouquets=rb, useful_carried=uc, remaining_pavilions=rp))

    @Rule(
        CandidateAggregate(cid=MATCH.cid, remaining_bouquets=MATCH.rb, useful_carried=MATCH.uc),
        TEST(lambda rb, uc: rb <= uc),
        NOT(CandidateHeuristicPart(cid=MATCH.cid, name="H_LOAD")),
        salience=450
    )
    def hload_zero(self, cid):
        self.declare(CandidateHeuristicPart(cid=cid, name="H_LOAD", value=0))

    @Rule(
        CandidateAggregate(cid=MATCH.cid, remaining_bouquets=MATCH.rb, useful_carried=MATCH.uc),
        MaxLoad(value=MATCH.max_load),
        TEST(lambda rb, uc: rb > uc),
        NOT(CandidateHeuristicPart(cid=MATCH.cid, name="H_LOAD")),
        salience=450
    )
    def hload_positive(self, cid, rb, uc, max_load):
        not_loaded = rb - uc ################################################### لما لا نلغي hload_zero
        value = (not_loaded + max_load - 1) // max_load
        self.declare(CandidateHeuristicPart(cid=cid, name="H_LOAD", value=value))

    @Rule(
        CandidateAggregate(cid=MATCH.cid, remaining_bouquets=MATCH.rb, useful_carried=MATCH.uc, remaining_pavilions=MATCH.remaining_pavilions),
        NOT(CandidateHeuristicPart(cid=MATCH.cid, name="H_UNLOAD")),
        salience=450
    )
    def hunload_part(self, cid, rb, remaining_pavilions):
        self.declare(CandidateHeuristicPart(cid=cid, name="H_UNLOAD", value=rb*remaining_pavilions))

    @Rule(
        CandidateNode(cid=MATCH.cid),
        NOT(CandidateRemainingNeed(cid=MATCH.cid)),
        NOT(CandidateHeuristicPart(cid=MATCH.cid, name="H_MOVE")),
        salience=445
    )
    def hmove_zero_no_remaining(self, cid):
        self.declare(CandidateHeuristicPart(cid=cid, name="H_MOVE", value=0))

    @Rule(
        CandidateNode(cid=MATCH.cid),
        CandidateAggregate(cid=MATCH.cid), ########################################################################################################
        NOT(CandidateMoveOption(cid=MATCH.cid)),
        NOT(CandidateHeuristicPart(cid=MATCH.cid, name="H_MOVE")),
        salience=440
    )
    def hmove_fallback_zero(self, cid):
        self.declare(CandidateHeuristicPart(cid=cid, name="H_MOVE", value=0))

    @Rule(
        CandidateNode(cid=MATCH.cid, g=MATCH.g),
        CandidateHeuristicPart(cid=MATCH.cid, name="H_MOVE", value=MATCH.hm),
        CandidateHeuristicPart(cid=MATCH.cid, name="H_LOAD", value=MATCH.hl),
        CandidateHeuristicPart(cid=MATCH.cid, name="H_UNLOAD", value=MATCH.hu),
        NOT(CandidateScore(cid=MATCH.cid)),
        salience=430
    )
    def compute_candidate_score(self, cid, g, hm, hl, hu):
        h = hm + hl + hu
        self.declare(CandidateScore(cid=cid, h=h, f=g + h))

    
    ################## Candidate signature, duplicate control, promotion
    
    @Rule(
        CandidateNode(cid=MATCH.cid),
        CandidatePosition(cid=MATCH.cid),
        CandidateScore(cid=MATCH.cid),
        NOT(CandidateStateSignature(cid=MATCH.cid)),
        NOT(CandidateRejected(cid=MATCH.cid)),
        salience=420
    )
    def build_candidate_signature_rule(self, cid):
        self.declare(CandidateStateSignature(cid=cid, sig=self.build_signature(cid, for_type="candidate")))

    @Rule(
        CandidateNode(cid=MATCH.cid, g=MATCH.g),
        CandidateStateSignature(cid=MATCH.cid, sig=MATCH.sig),
        BestStateCost(sig=MATCH.sig, g=MATCH.best_g, node_id=MATCH.best_node_id),
        TEST(lambda g, best_g: g >= best_g),
        NOT(CandidateRejected(cid=MATCH.cid)),
        NOT(SearchNode(node_id=MATCH.cid)),
        NOT(CandidateAccepted(cid=MATCH.cid)),
        salience=410
    )
    def reject_duplicate_or_worse_candidate(self, cid, g, sig, best_g, best_node_id):
        self.declare(CandidateRejected(cid=cid, reason=f"DUPLICATE_OR_WORSE_THAN:{best_node_id}"))

    @Rule(
        CandidateNode(cid=MATCH.cid,
            parent=MATCH.parent,
            action=MATCH.action,
            g=MATCH.g,
            depth=MATCH.depth,
            order=MATCH.order,
            load_total=MATCH.load_total
        ),
        CandidateScore(cid=MATCH.cid, h=MATCH.h, f=MATCH.f),
        CandidatePosition(cid=MATCH.cid, x=MATCH.x, y=MATCH.y),
        CandidateStateSignature(cid=MATCH.cid, sig=MATCH.sig),
        NOT(CandidateRejected(cid=MATCH.cid)),
        NOT(SearchNode(node_id=MATCH.cid)),
        salience=400
    )
    def promote_candidate_metadata(self, cid, parent, action, g, h, f, depth, order, load_total, x, y, sig):
        self.declare(SearchNode(node_id=cid,
                        g=g, h=h, f=f,
                        parent=parent,
                        action=action,
                        depth=depth,
                        order=order,
                        load_total=load_total)
                    )
        self.declare(NodePosition(node_id=cid, x=x, y=y))
        self.declare(NodeStateSignature(node_id=cid, sig=sig))
        self.declare(TreeEdge(parent=parent, child=cid, action=action, cost=1))
        self.declare(CandidateAccepted(cid=cid))
        print(f"[PROMOTE] {cid} (g={g}, h={h}, f={f})")
        print(f"Position (x={x}, y={y})")

    @Rule(
        CandidateAccepted(cid=MATCH.cid),
        SearchNode(node_id=MATCH.cid, g=MATCH.g),
        NodeStateSignature(node_id=MATCH.cid, sig=MATCH.sig),
        NOT(BestStateCost(sig=MATCH.sig)),
        salience=390
    )
    def register_new_best_state_cost(self, cid, sig, g):
        self.declare(BestStateCost(sig=sig, g=g, node_id=cid))

    @Rule(
        AS.old_best << BestStateCost(sig=MATCH.sig, g=MATCH.old_g, node_id=MATCH.old_node_id),
        CandidateAccepted(cid=MATCH.cid),
        SearchNode(node_id=MATCH.cid, g=MATCH.new_g),
        NodeStateSignature(node_id=MATCH.cid, sig=MATCH.sig),
        TEST(lambda new_g, old_g: new_g < old_g),
        salience=390
    )
    def replace_best_state_cost(self, old_best, sig, old_g, old_node_id, cid, new_g):
        self.retract(old_best)
        self.declare(BestStateCost(sig=sig, g=new_g, node_id=cid))
        self.declare(DominatedNode(node_id=old_node_id, new_node_id=cid))
        print(f"old_node_id: {old_node_id} -- new_node_id: {cid}")

    @Rule(
        CandidateAccepted(cid=MATCH.cid),
        CandidateLoad(cid=MATCH.cid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty),
        NOT(NodeLoad(node_id=MATCH.cid, lid=MATCH.lid, flower=MATCH.flower, color=MATCH.color, qty=MATCH.qty)),
        salience=385
    )
    def promote_candidate_load(self, cid, lid, flower, color, qty):
        self.declare(NodeLoad(node_id=cid, lid=lid, flower=flower, color=color, qty=qty))

    @Rule(CandidateAccepted(cid=MATCH.cid),
        CandidateRemainingNeed(cid=MATCH.cid, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty),
        NOT(NodeRemainingNeed(node_id=MATCH.cid, pid=MATCH.pid, color=MATCH.color, qty=MATCH.qty)),
        salience=385
    )
    def promote_candidate_remaining_need(self, cid, pid, color, qty):
        self.declare(NodeRemainingNeed(node_id=cid, pid=pid, color=color, qty=qty))

    @Rule(CandidateAccepted(cid=MATCH.cid),
        SearchNode(node_id=MATCH.cid),
        NOT(OpenNode(node_id=MATCH.cid)),
        NOT(ActiveNode(node_id=MATCH.cid)),
        NOT(ClosedNode(node_id=MATCH.cid)),
        salience=370
    )
    def open_promoted_candidate(self, cid):
        self.declare(OpenNode(node_id=cid))
        print(f"[OPEN] {cid}")

    @Rule(
        AS.active_fact << ActiveNode(node_id=MATCH.node_id),
        NOT(GoalFound()),
        NOT(ClosedNode(node_id=MATCH.node_id)),
        salience=300
    )
    def close_active_node_after_expansion(self, active_fact, node_id):
        self.retract(active_fact)
        self.declare(ClosedNode(node_id=node_id))
        self.declare(ExpandedNode(node_id=node_id))
        print(f"[CLOSE] {node_id}")


    ########################## Solution reconstruction and output ###############
    
    # هنا سنستخدم بعضاً من حلقات التكرار وحلقات الشرط لكتابة النتائج والاحصائيات للكونسول

    @Rule(GoalFound(node_id=MATCH.goal), NOT(SolutionPrintingStarted(goal=MATCH.goal)), salience=260)
    def start_solution_trace(self, goal):
        self.declare(SolutionPrintingStarted(goal=goal))
        self.declare(SolutionTrace(node_id=goal))

    @Rule(
        SolutionTrace(node_id=MATCH.node_id),
        SearchNode(node_id=MATCH.node_id, parent=MATCH.parent, action=MATCH.action, depth=MATCH.depth, g=MATCH.g),
        NodePosition(node_id=MATCH.node_id, x=MATCH.x, y=MATCH.y),
        NOT(SolutionNode(node_id=MATCH.node_id)),
        salience=255
    )
    def add_solution_node(self, node_id, parent, action, depth, g, x, y):
        self.declare(SolutionNode(node_id=node_id, parent=parent, action=action, depth=depth, g=g, x=x, y=y))

    @Rule(
        SolutionTrace(node_id=MATCH.node_id),
        SearchNode(node_id=MATCH.node_id, parent=MATCH.parent),
        TEST(lambda parent: parent != "NONE"),
        NOT(SolutionTrace(node_id=MATCH.parent)),
        salience=250
    )
    def trace_parent_node(self, parent):
        self.declare(SolutionTrace(node_id=parent))

    @Rule(
        GoalFound(node_id=MATCH.goal),
        SolutionNode(parent="NONE"),
        NOT(SolutionComplete(goal=MATCH.goal)),
        salience=260
    )
    def mark_solution_complete(self, goal):
        self.declare(SolutionComplete(goal=goal))
        print("\n========== SOLUTION PATH ==========")

    @Rule(
        GoalFound(nid=MATCH.goal),
        SolutionNode(nid="N0"),
        NOT(SolutionComplete(goal=MATCH.goal)),
        salience=260
    )
    def mark_solution_complete_from_root_node(self, goal):
        self.declare(SolutionComplete(goal=goal))
        print("\n========== SOLUTION PATH ==========")

    @Rule(SolutionComplete(goal=MATCH.goal),
        SolutionNode(node_id=MATCH.n1, depth=MATCH.d1),
        SolutionNode(node_id=MATCH.n2, depth=MATCH.d2),
        NOT(SolutionStepPrinted(node_id=MATCH.n1)),
        NOT(SolutionStepPrinted(node_id=MATCH.n2)),
        TEST(lambda n1, n2, d1, d2: n1 != n2 and d1 > d2),
        NOT(NotNextSolutionStep(node_id=MATCH.n1, better=MATCH.n2)),
        salience=258
    )
    def mark_not_next_solution_step(self, n1, n2):
        self.declare(NotNextSolutionStep(node_id=n1, better=n2))

    @Rule(
        AS.not_next << NotNextSolutionStep(node_id=MATCH.node_id, better=MATCH.better),
        SolutionStepPrinted(node_id=MATCH.better),
        salience=257
    )
    def cleanup_not_next_step(self, not_next):
        self.retract(not_next)

    @Rule(
        SolutionComplete(goal=MATCH.goal),
        SolutionNode(node_id=MATCH.node_id, parent=MATCH.parent, action=MATCH.action, depth=MATCH.depth, g=MATCH.g, x=MATCH.x, y=MATCH.y),
        NodeActionDescription(node_id=MATCH.node_id, text=MATCH.text),
        NOT(SolutionStepPrinted(node_id=MATCH.node_id)),
        NOT(NotNextSolutionStep(node_id=MATCH.node_id)),
        salience=256
    )
    def print_next_solution_step(self, node_id, parent, depth, g, text, x, y):
        self.declare(SolutionStepPrinted(node_id=node_id))
        print(f"{depth}. {text} | node={node_id} | parent={parent} | cost_so_far={g} | pos=({x}, {y})")

    @Rule(
        GoalFound(node_id=MATCH.goal),
        SearchNode(node_id=MATCH.goal, g=MATCH.total_cost, depth=MATCH.depth),
        SolutionComplete(goal=MATCH.goal),
        NOT(SolutionCostPrinted(goal=MATCH.goal)),
        salience=253
    )
    def print_solution_cost(self, goal, total_cost, depth):
        self.declare(SolutionCostPrinted(goal=goal))
        print("========== RESULT ==========")
        print(f"Goal node: {goal}")
        print(f"Total cost: {total_cost}")
        print(f"Number of actions: {depth}")
        self.halt()

    # لطباعة بعضا من الاحصائيات
    @Rule(GoalFound(), NOT(StatisticsPrinted()), salience=254)
    def print_statistics(self):
        search_nodes = open_nodes = closed_nodes = edges = dominated = 0
        for fact in self.facts.values():
            if isinstance(fact, SearchNode):
                search_nodes += 1
            elif isinstance(fact, OpenNode):
                open_nodes += 1
            elif isinstance(fact, ClosedNode):
                closed_nodes += 1
            elif isinstance(fact, TreeEdge):
                edges += 1
            elif isinstance(fact, DominatedNode):
                dominated += 1

        self.declare(StatisticsPrinted())
        print("========== SEARCH STATISTICS ==========")
        print(f"Search nodes: {search_nodes}")
        print(f"Open nodes remaining: {open_nodes}")
        print(f"Closed nodes: {closed_nodes}")
        print(f"Tree edges: {edges}")
        print(f"Dominated nodes: {dominated}")

    ###################################     Cleanup     ####################################

    @Rule(OpenNode(node_id=MATCH.cid), AS.cnode << CandidateNode(cid=MATCH.cid), salience=690)
    def cleanup_candidate_node(self, cnode):
        self.retract(cnode)

    @Rule(OpenNode(node_id=MATCH.cid), AS.cpos << CandidatePosition(cid=MATCH.cid), salience=690)
    def cleanup_candidate_position(self, cpos):
        self.retract(cpos)

    @Rule(OpenNode(node_id=MATCH.cid), AS.cload << CandidateLoad(cid=MATCH.cid), salience=690)
    def cleanup_candidate_load(self, cload):
        self.retract(cload)

    @Rule(OpenNode(node_id=MATCH.cid), AS.crem << CandidateRemainingNeed(cid=MATCH.cid), salience=690)
    def cleanup_candidate_remaining_need(self, crem):
        self.retract(crem)

    @Rule(OpenNode(node_id=MATCH.cid), AS.csig << CandidateStateSignature(cid=MATCH.cid), salience=690)
    def cleanup_candidate_signature(self, csig):
        self.retract(csig)

    @Rule(OpenNode(node_id=MATCH.cid), AS.cscore << CandidateScore(cid=MATCH.cid), salience=690)
    def cleanup_candidate_score(self, cscore):
        self.retract(cscore)

    @Rule(OpenNode(node_id=MATCH.cid), AS.acc << CandidateAccepted(cid=MATCH.cid), salience=690)
    def cleanup_candidate_accepted(self, acc):
        self.retract(acc)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.cnode << CandidateNode(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_node(self, cnode):
        self.retract(cnode)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.cpos << CandidatePosition(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_position(self, cpos):
        self.retract(cpos)


    @Rule(OpenNode(node_id=MATCH.cid), AS.chp << CandidateHeuristicPart(cid=MATCH.cid), salience=690)
    def cleanup_candidate_heuristic_part(self, chp):
        self.retract(chp)

    @Rule(OpenNode(node_id=MATCH.cid), AS.cmo << CandidateMoveOption(cid=MATCH.cid), salience=690)
    def cleanup_candidate_move_option(self, cmo):
        self.retract(cmo)

    @Rule(OpenNode(node_id=MATCH.cid), AS.nbmo << NotBestMoveOption(cid=MATCH.cid), salience=690)
    def cleanup_not_best_move_option(self, nbmo):
        self.retract(nbmo)

    @Rule(OpenNode(node_id=MATCH.cid), AS.cagg << CandidateAggregate(cid=MATCH.cid), salience=690)
    def cleanup_candidate_aggregate(self, cagg):
        self.retract(cagg)


    @Rule(CandidateRejected(cid=MATCH.cid), AS.cload << CandidateLoad(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_load(self, cload):
        self.retract(cload)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.crem << CandidateRemainingNeed(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_remaining_need(self, crem):
        self.retract(crem)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.csig << CandidateStateSignature(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_signature(self, csig):
        self.retract(csig)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.cscore << CandidateScore(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_score(self, cscore):
        self.retract(cscore)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.chp << CandidateHeuristicPart(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_heuristic_part(self, chp):
        self.retract(chp)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.cmo << CandidateMoveOption(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_move_option(self, cmo):
        self.retract(cmo)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.nbmo << NotBestMoveOption(cid=MATCH.cid), salience=690)
    def cleanup_rejected_not_best_move_option(self, nbmo):
        self.retract(nbmo)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.cagg << CandidateAggregate(cid=MATCH.cid), salience=690)
    def cleanup_rejected_candidate_aggregate(self, cagg):
        self.retract(cagg)

    @Rule(
        AS.rej << CandidateRejected(cid=MATCH.cid),
        NOT(CandidateNode(cid=MATCH.cid)),
        NOT(CandidatePosition(cid=MATCH.cid)),
        NOT(CandidateLoad(cid=MATCH.cid)),
        NOT(CandidateRemainingNeed(cid=MATCH.cid)),
        NOT(CandidateStateSignature(cid=MATCH.cid)),
        NOT(CandidateScore(cid=MATCH.cid)),
        NOT(CandidateHeuristicPart(cid=MATCH.cid)),
        NOT(CandidateMoveOption(cid=MATCH.cid)),
        NOT(CandidateAggregate(cid=MATCH.cid)),
        salience=680
    )
    def cleanup_candidate_rejected_marker(self, rej):
        self.retract(rej)


    @Rule(OpenNode(node_id=MATCH.cid), AS.lcl << LoadCandidateLink(cid=MATCH.cid), salience=690)
    def cleanup_load_candidate_link(self, lcl):
        self.retract(lcl)

    @Rule(OpenNode(node_id=MATCH.cid), AS.ucl << UnloadCandidateLink(cid=MATCH.cid), salience=690)
    def cleanup_unload_candidate_link(self, ucl):
        self.retract(ucl)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.lcl << LoadCandidateLink(cid=MATCH.cid), salience=690)
    def cleanup_rejected_load_candidate_link(self, lcl):
        self.retract(lcl)

    @Rule(CandidateRejected(cid=MATCH.cid), AS.ucl << UnloadCandidateLink(cid=MATCH.cid), salience=690)
    def cleanup_rejected_unload_candidate_link(self, ucl):
        self.retract(ucl)


    @Rule(AS.open_fact << OpenNode(node_id=MATCH.node_id), DominatedNode(node_id=MATCH.node_id), salience=805)
    def retract_open_dominated_node(self, open_fact):
        self.retract(open_fact)

    @Rule(AS.nb << NotBest(node_id=MATCH.node_id, better=MATCH.better), DominatedNode(node_id=MATCH.better), salience=805)
    def cleanup_not_best_if_better_dominated(self, nb):
        self.retract(nb)


    #############################    Plan cleanup after parent expansion    ################################

    @Rule(ClosedNode(node_id=MATCH.parent), AS.ln << LoadableNeed(parent=MATCH.parent), salience=250)
    def cleanup_closed_loadable_need(self, ln):
        self.retract(ln)

    @Rule(ClosedNode(node_id=MATCH.parent), AS.mg << MoveGenerated(parent=MATCH.parent), salience=250)
    def cleanup_closed_move_generated(self, mg):
        self.retract(mg)

    @Rule(ClosedNode(node_id=MATCH.parent), LoadPlan(lpid=MATCH.lpid, parent=MATCH.parent), AS.item << LoadPlanItem(lpid=MATCH.lpid), salience=250)
    def cleanup_closed_load_plan_item(self, item):
        self.retract(item)

    @Rule(ClosedNode(node_id=MATCH.parent), AS.lp << LoadPlan(lpid=MATCH.lpid, parent=MATCH.parent), salience=245)
    def cleanup_closed_load_plan(self, lp):
        self.retract(lp)

    # @Rule(AS.ready << LoadPlanReady(lpid=MATCH.lpid), NOT(LoadPlan(lpid=MATCH.lpid)), salience=245)
    # def cleanup_orphan_load_plan_ready(self, ready):
    #     self.retract(ready)

    @Rule(AS.der << LoadPlanDerived(new_lpid=MATCH.lpid), NOT(LoadPlan(lpid=MATCH.lpid)), salience=245)
    def cleanup_orphan_load_plan_derived_new(self, der):
        self.retract(der)

    @Rule(AS.der << LoadPlanDerived(old_lpid=MATCH.lpid), NOT(LoadPlan(lpid=MATCH.lpid)), salience=245)
    def cleanup_orphan_load_plan_derived_old(self, der):
        self.retract(der)

    # @Rule(AS.gen << LoadPlanGenerated(parent=MATCH.parent), ClosedNode(node_id=MATCH.parent), salience=245)
    # def cleanup_closed_load_plan_generated(self, gen):
    #     self.retract(gen)

    @Rule(AS.gen << LoadCandidateGenerated(lpid=MATCH.lpid), NOT(LoadPlan(lpid=MATCH.lpid)), salience=245)
    def cleanup_orphan_load_candidate_generated(self, gen):
        self.retract(gen)

    @Rule(ClosedNode(node_id=MATCH.parent), AS.ui << UnloadableItem(parent=MATCH.parent), salience=250)
    def cleanup_closed_unloadable_item(self, ui):
        self.retract(ui)

    @Rule(ClosedNode(node_id=MATCH.parent), UnloadPlan(upid=MATCH.upid, parent=MATCH.parent), AS.item << UnloadPlanItem(upid=MATCH.upid), salience=250)
    def cleanup_closed_unload_plan_item(self, item):
        self.retract(item)

    @Rule(ClosedNode(node_id=MATCH.parent), AS.up << UnloadPlan(upid=MATCH.upid, parent=MATCH.parent), salience=245)
    def cleanup_closed_unload_plan(self, up):
        self.retract(up)

    # @Rule(AS.ready << UnloadPlanReady(upid=MATCH.upid), NOT(UnloadPlan(upid=MATCH.upid)), salience=245)
    # def cleanup_orphan_unload_plan_ready(self, ready):
    #     self.retract(ready)

    @Rule(AS.der << UnloadPlanDerived(new_upid=MATCH.upid), NOT(UnloadPlan(upid=MATCH.upid)), salience=245)
    def cleanup_orphan_unload_plan_derived_new(self, der):
        self.retract(der)

    @Rule(AS.der << UnloadPlanDerived(old_upid=MATCH.upid), NOT(UnloadPlan(upid=MATCH.upid)), salience=245)
    def cleanup_orphan_unload_plan_derived_old(self, der):
        self.retract(der)

    @Rule(AS.gen << UnloadCandidateGenerated(upid=MATCH.upid), NOT(UnloadPlan(upid=MATCH.upid)), salience=245)
    def cleanup_orphan_unload_candidate_generated(self, gen):
        self.retract(gen)


    @Rule(
        LoadPlan(lpid=MATCH.l1, parent=MATCH.parent, total=MATCH.t1),
        LoadPlan(lpid=MATCH.l2, parent=MATCH.parent, total=MATCH.t2),
        TEST(lambda l1, l2, t1, t2: l1 != l2 and t1 < t2),
        NOT(NotMaximalLoadPlan(lpid=MATCH.l1)),
        salience=575
    )
    def mark_not_maximal_load_plan(self, l1):
        self.declare(NotMaximalLoadPlan(lpid=l1))

    @Rule(
        UnloadPlan(upid=MATCH.u1, parent=MATCH.parent, pid=MATCH.pid, total_delivered=MATCH.t1),
        UnloadPlan(upid=MATCH.u2, parent=MATCH.parent, pid=MATCH.pid, total_delivered=MATCH.t2),
        TEST(lambda u1, u2, t1, t2: u1 != u2 and t1 < t2),
        NOT(NotMaximalUnloadPlan(upid=MATCH.u1)),
        salience=575
    )
    def mark_not_maximal_unload_plan(self, u1):
        self.declare(NotMaximalUnloadPlan(upid=u1))


    @Rule(AS.nm << NotMaximalLoadPlan(lpid=MATCH.lpid), NOT(LoadPlan(lpid=MATCH.lpid)), salience=245)
    def cleanup_orphan_not_maximal_load_plan(self, nm):
        self.retract(nm)

    @Rule(AS.nm << NotMaximalUnloadPlan(upid=MATCH.upid), NOT(UnloadPlan(upid=MATCH.upid)), salience=245)
    def cleanup_orphan_not_maximal_unload_plan(self, nm):
        self.retract(nm)
