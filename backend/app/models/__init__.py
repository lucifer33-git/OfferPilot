"""模型包：导入即注册到 Base.metadata，供建表与迁移使用。"""

from app.models.admin_audit import AUDIT_ACTIONS, AdminRoleAudit
from app.models.agent import (
    KNOWLEDGE_CATEGORIES,
    KNOWLEDGE_STATUSES,
    MODERATION_CONTENT_TYPES,
    MODERATION_DECISIONS,
    AgentKnowledgeEntry,
    CommunityComment,
    CommunityCommentLike,
    CommunityPost,
    CommunityPostLike,
    ModerationRecord,
)
from app.models.ai_config import AI_CONFIG_STATUSES, AI_PROVIDERS, UserAIConfig
from app.models.assistant import (
    ASSISTANT_MESSAGE_ROLES,
    AssistantMessage,
    AssistantSession,
)
from app.models.company import Company
from app.models.dictionary import DimIndustry, DimMajor, DimSkill
from app.models.feedback import FEEDBACK_STATUSES, FEEDBACK_TYPES, UserFeedback
from app.models.job import Job, JobMajor, JobSkill
from app.models.learning import (
    CATEGORY_COMPUTER,
    CATEGORY_ENGLISH_GRAMMAR,
    CATEGORY_FINANCE_ACCOUNTING,
    CATEGORY_MATH_CALCULUS,
    CATEGORY_MATH_LINEAR_ALGEBRA,
    CATEGORY_MATH_PROB_STATS,
    JOB_PROFILE_CATEGORIES,
    LEARNING_CATEGORIES,
    LEARNING_DIFFICULTIES,
    LEARNING_STATUSES,
    LearningResource,
    LearningResourceAudit,
)
from app.models.learning_profile import (
    DEMAND_DIRECTION_STATUSES,
    DEMAND_REQUEST_STATUSES,
    DEMAND_SOURCES,
    JOB_PROFILE_STATUSES,
    JobSkillProfile,
    LearningDemandFeedback,
)
from app.models.market import JobMarketStat
from app.models.message import Conversation, ConversationReadState, Message
from app.models.moderation_action import MODERATION_ACTIONS, ModerationAction
from app.models.platform_ai import (
    PLATFORM_AI_SCOPE,
    PLATFORM_AI_STATUSES,
    PlatformAIConfig,
    PlatformAIConfigAudit,
    PlatformAIUsage,
)
from app.models.profile import (
    Education,
    ProjectExperience,
    StudentProfile,
    UserSkill,
)
from app.models.quota_check_in import QuotaCheckIn
from app.models.report import DataSnapshot, Report
from app.models.resume import (
    RESUME_FILE_TYPES,
    RESUME_TASK_STATUSES,
    ResumeArtifact,
    ResumeTask,
)
from app.models.study_plan import (
    EXERCISE_DIFFICULTIES,
    KNOWLEDGE_POINT_CATEGORIES,
    STUDY_PLAN_STATUSES,
    STUDY_PRIORITIES,
    STUDY_TASK_STATUSES,
    StudyPlan,
    StudyPlanTask,
)
from app.models.team import TEAM_APPLICATION_STATUSES, TeamApplication
from app.models.tech_frontier import TechFrontierRepo
from app.models.user import EntitlementType, User, UserRole, UserStatus
from app.models.user_session import UserSession
from app.models.verification_code import VerificationCode

__all__ = [
    "AI_CONFIG_STATUSES",
    "AI_PROVIDERS",
    "ASSISTANT_MESSAGE_ROLES",
    "AUDIT_ACTIONS",
    "AdminRoleAudit",
    "AssistantMessage",
    "AssistantSession",
    "CATEGORY_COMPUTER",
    "CATEGORY_ENGLISH_GRAMMAR",
    "CATEGORY_FINANCE_ACCOUNTING",
    "CATEGORY_MATH_CALCULUS",
    "CATEGORY_MATH_LINEAR_ALGEBRA",
    "CATEGORY_MATH_PROB_STATS",
    "DEMAND_DIRECTION_STATUSES",
    "DEMAND_REQUEST_STATUSES",
    "DEMAND_SOURCES",
    "JOB_PROFILE_CATEGORIES",
    "JOB_PROFILE_STATUSES",
    "KNOWLEDGE_CATEGORIES",
    "KNOWLEDGE_STATUSES",
    "LEARNING_CATEGORIES",
    "LEARNING_DIFFICULTIES",
    "LEARNING_STATUSES",
    "MODERATION_ACTIONS",
    "MODERATION_CONTENT_TYPES",
    "MODERATION_DECISIONS",
    "PLATFORM_AI_SCOPE",
    "PLATFORM_AI_STATUSES",
    "STUDY_PLAN_STATUSES",
    "STUDY_PRIORITIES",
    "STUDY_TASK_STATUSES",
    "TEAM_APPLICATION_STATUSES",
    "AgentKnowledgeEntry",
    "Company",
    "CommunityComment",
    "CommunityCommentLike",
    "CommunityPost",
    "CommunityPostLike",
    "Conversation",
    "ConversationReadState",
    "DataSnapshot",
    "DimIndustry",
    "DimMajor",
    "DimSkill",
    "Education",
    "EntitlementType",
    "FEEDBACK_STATUSES",
    "FEEDBACK_TYPES",
    "Job",
    "JobMajor",
    "JobMarketStat",
    "JobSkill",
    "JobSkillProfile",
    "LearningDemandFeedback",
    "LearningResource",
    "LearningResourceAudit",
    "Message",
    "ModerationAction",
    "ModerationRecord",
    "PlatformAIConfig",
    "PlatformAIConfigAudit",
    "PlatformAIUsage",
    "ProjectExperience",
    "QuotaCheckIn",
    "RESUME_FILE_TYPES",
    "RESUME_TASK_STATUSES",
    "Report",
    "ResumeArtifact",
    "ResumeTask",
    "StudentProfile",
    "StudyPlan",
    "StudyPlanTask",
    "EXERCISE_DIFFICULTIES",
    "KNOWLEDGE_POINT_CATEGORIES",
    "TeamApplication",
    "TechFrontierRepo",
    "User",
    "UserAIConfig",
    "UserFeedback",
    "UserRole",
    "UserSession",
    "UserSkill",
    "UserStatus",
    "VerificationCode",
]
