""" Knowledge facts for the Flower Delivery KBS project. """

import collections
import collections.abc

if not hasattr(collections, "Mapping"):
    collections.Mapping = collections.abc.Mapping

from experta import Fact


######## 1. Static World Facts ########

# Fields: (width: int, height: int)
class Grid(Fact): pass

# Fields: (x: int, y: int)
class Cell(Fact): pass

# Fields:(
#     x: int,
#     y: int,
#     action: MOVE_UP / MOVE_DOWN / MOVE_LEFT / MOVE_RIGHT
# )
class Action(Fact): pass

class Distance(Fact): pass

# Fields:(
#     x: int,
#     y: int
# )
class Warehouse(Fact): pass

# Fields:(
#     x : int,
#     y : int
# )
class RobotStart(Fact): pass
class Pavilion(Fact): pass
class PavilionNeedQty(Fact): pass
class InitialNeed(Fact): pass
class FlowerColor(Fact): pass
class MaxLoad(Fact): pass

class InvalidKnowledge(Fact): pass


######### 2- Search Node and Atomic State Facts ########

class SearchNode(Fact): pass
class NodePosition(Fact): pass
class NodeLoad(Fact): pass
class NodeRemainingNeed(Fact): pass
class NodeStateSignature(Fact): pass
class BestStateCost(Fact): pass

# Fields: (nid: dominated node, reason: explanation)
class DominatedNode(Fact): pass


######### 3- Candidate Facts ########

class CandidateNode(Fact): pass
class CandidatePosition(Fact): pass
class CandidateLoad(Fact): pass
class CandidateRemainingNeed(Fact): pass
class CandidateRejected(Fact): pass
class CandidateAccepted(Fact): pass
class CandidateStateSignature(Fact): pass
class CandidateScore(Fact): pass


######### 4- Search Control Facts ########

class OpenNode(Fact): pass
class ActiveNode(Fact): pass
class ClosedNode(Fact): pass
class ExpandedNode(Fact): pass
class NotBest(Fact): pass
class GoalFound(Fact): pass
class NoSolution(Fact): pass


# 5. Loading Facts

class LoadableNeed(Fact): pass
class LoadPlan(Fact): pass
class LoadPlanItem(Fact): pass
class LoadPlanDerived(Fact): pass
class LoadPlanReady(Fact): pass
class LoadPlanGenerated(Fact): pass
class LoadCandidateGenerated(Fact): pass
class LoadCandidateLink(Fact): pass
class NotMaximalLoadPlan(Fact): pass


################### 6- Unloading Facts ################

class UnloadableItem(Fact): pass
class UnloadPlan(Fact): pass
class UnloadPlanItem(Fact): pass
class UnloadPlanDerived(Fact): pass
class UnloadPlanReady(Fact): pass
class UnloadCandidateGenerated(Fact): pass
class UnloadCandidateLink(Fact): pass
class NotMaximalUnloadPlan(Fact): pass


################## 7. Heuristic Facts ###########################

class CandidateHeuristicPart(Fact): pass
class CandidateMoveOption(Fact): pass
class NotBestMoveOption(Fact): pass
class CandidateAggregate(Fact): pass



##################### 8- Input /Output / Trace Facts  #####################

class Question(Fact): pass
class Answer(Fact): pass

class TreeEdge(Fact): pass
class MoveGenerated(Fact): pass

class NodeActionDescription(Fact): pass
class NodeActionItem(Fact): pass

class SolutionTrace(Fact): pass
class SolutionNode(Fact): pass
class SolutionComplete(Fact): pass
class SolutionPrintingStarted(Fact): pass
class SolutionStepPrinted(Fact): pass
class NotNextSolutionStep(Fact): pass
class SolutionCostPrinted(Fact): pass

class PrintedSolution(Fact): pass
class TreeEdgePrinted(Fact): pass
class StatisticsPrinted(Fact): pass
