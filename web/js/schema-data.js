/* ============================================================
 * 表结构快照  schema-data.js  —— 自动生成，请勿手改
 * ------------------------------------------------------------
 * 生成方式：python tools/export_schema.py
 * 数据来源：backend/models.py（SQLAlchemy 模型）
 * 使用者：database.html（表浏览器）、index.html（管理端域分布统计）
 *
 * 结构：对象只有一个 tables 键，值是表对象数组
 *   表   { name 表名, domain 业务域, desc 说明,
 *          columns[{name,type,nullable,pk,fk,default}],
 *          unique[{name,cols}], checks[{name,sql}], indexes[{name,cols,unique}] }
 *   其中 fk 写成 "表名.字段名"，便于反查子表。
 * 表结构改了 → 重新跑生成脚本，不要直接编辑本文件。
 * ============================================================ */
window.SCHEMA = {
 "tables": [
  {
   "name": "model_version",
   "domain": "识别",
   "desc": "识别/决策模型版本与灰度比例",
   "columns": [
    {
     "name": "model_version_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "name",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "kind",
     "type": "VARCHAR(16)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "recognition"
    },
    {
     "name": "gray_ratio",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0.0"
    },
    {
     "name": "is_active",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "note",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": null,
     "cols": [
      "name"
     ]
    }
   ],
   "checks": [],
   "indexes": []
  },
  {
   "name": "operator",
   "domain": "词条",
   "desc": "干员基础信息（职业/稀有度/主题版本）",
   "columns": [
    {
     "name": "operator_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "name",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "profession",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "rarity",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "is_temp_only",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "theme_version",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": []
  },
  {
   "name": "pro_code",
   "domain": "用户与运维",
   "desc": "赞助兑换码（一码一用，记录使用者）",
   "columns": [
    {
     "name": "code_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "code",
     "type": "VARCHAR(64)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "used_by",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "used_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "note",
     "type": "VARCHAR(128)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_pro_code_code",
     "cols": [
      "code"
     ],
     "unique": true
    }
   ]
  },
  {
   "name": "region",
   "domain": "词条",
   "desc": "层与区域，含基础行动力",
   "columns": [
    {
     "name": "region_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "layer",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "name",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "action_points_base",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": []
  },
  {
   "name": "relic",
   "domain": "词条",
   "desc": "藏品基础信息",
   "columns": [
    {
     "name": "relic_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "name",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "effect_text",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "tags",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "theme_version",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": []
  },
  {
   "name": "schema_version",
   "domain": "运维",
   "desc": "迁移版本记录（运维表）",
   "columns": [
    {
     "name": "version_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "version",
     "type": "VARCHAR(32)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "applied_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "note",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": []
  },
  {
   "name": "user",
   "domain": "用户与运维",
   "desc": "账号：口令哈希、角色、令牌版本、偏好",
   "columns": [
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "nickname",
     "type": "VARCHAR(64)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "password_hash",
     "type": "VARCHAR(255)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": ""
    },
    {
     "name": "role",
     "type": "VARCHAR(16)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "player"
    },
    {
     "name": "is_super",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "token_version",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "is_active",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "1"
    },
    {
     "name": "last_login_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "muted_until",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "weight_pref_json",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "email",
     "type": "VARCHAR(254)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "email_verified_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": null,
     "cols": [
      "nickname"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_user_email",
     "cols": [
      "email"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "admin_audit_log",
   "domain": "用户与运维",
   "desc": "管理端写操作审计：谁、对哪张表、什么动作",
   "columns": [
    {
     "name": "log_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "admin_user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "action",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "target_table",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "target_id",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "detail_json",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": []
  },
  {
   "name": "block",
   "domain": "社区",
   "desc": "拉黑关系（单向记录，读取时按双向屏蔽）",
   "columns": [
    {
     "name": "block_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "blocked_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": "uq_block_pair",
     "cols": [
      "user_id",
      "blocked_id"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_block_blocked_id",
     "cols": [
      "blocked_id"
     ],
     "unique": false
    },
    {
     "name": "ix_block_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "email_verification",
   "domain": "用户与运维",
   "desc": "绑定邮箱验证码（6 位，哈希存储，15 分钟过期）",
   "columns": [
    {
     "name": "verify_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "email",
     "type": "VARCHAR(254)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "code_hash",
     "type": "VARCHAR(64)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "expire_at",
     "type": "DATETIME",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "used_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_email_verification_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "friendship",
   "domain": "社区",
   "desc": "好友关系（pending / accepted / rejected）",
   "columns": [
    {
     "name": "friendship_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "friend_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(16)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "pending"
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": "uq_friendship_pair",
     "cols": [
      "user_id",
      "friend_id"
     ]
    }
   ],
   "checks": [
    {
     "name": "ck_friendship_not_self",
     "sql": "user_id <> friend_id"
    }
   ],
   "indexes": [
    {
     "name": "ix_friendship_friend_id",
     "cols": [
      "friend_id"
     ],
     "unique": false
    },
    {
     "name": "ix_friendship_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "image_asset",
   "domain": "识别",
   "desc": "上传原图：哈希、存储路径、体积",
   "columns": [
    {
     "name": "image_asset_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "sha256",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "storage_path",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "size_bytes",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_image_asset_sha256",
     "cols": [
      "sha256"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "loadout_preset",
   "domain": "改表新增",
   "desc": "编队/藏品组合预设（主表）",
   "columns": [
    {
     "name": "preset_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "name",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "description",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_loadout_preset_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "message",
   "domain": "社区",
   "desc": "好友私聊消息（可撤回）",
   "columns": [
    {
     "name": "message_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "from_user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "to_user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "content",
     "type": "TEXT",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "read_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "deleted_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_message_from_user_id",
     "cols": [
      "from_user_id"
     ],
     "unique": false
    },
    {
     "name": "ix_message_to_user_id",
     "cols": [
      "to_user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "notification",
   "domain": "社区",
   "desc": "站内通知（评论、好友、申诉、管理处置）",
   "columns": [
    {
     "name": "notification_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "type",
     "type": "VARCHAR(24)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "ref_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "text",
     "type": "VARCHAR(200)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "read_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_notification_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "password_reset_request",
   "domain": "用户与运维",
   "desc": "忘记密码申请（未绑定邮箱时转管理员处理）",
   "columns": [
    {
     "name": "request_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "nickname",
     "type": "VARCHAR(64)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "contact",
     "type": "VARCHAR(128)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "note",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(16)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "pending"
    },
    {
     "name": "handled_by",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "handled_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_password_reset_request_create_time",
     "cols": [
      "create_time"
     ],
     "unique": false
    },
    {
     "name": "ix_password_reset_request_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "password_reset_token",
   "domain": "用户与运维",
   "desc": "一次性密码重置令牌（只存哈希，30 分钟过期）",
   "columns": [
    {
     "name": "token_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "token_hash",
     "type": "VARCHAR(64)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "expire_at",
     "type": "DATETIME",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "used_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "request_ip",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_password_reset_token_create_time",
     "cols": [
      "create_time"
     ],
     "unique": false
    },
    {
     "name": "ix_password_reset_token_token_hash",
     "cols": [
      "token_hash"
     ],
     "unique": true
    },
    {
     "name": "ix_password_reset_token_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "post",
   "domain": "社区",
   "desc": "广场帖子（内容、配图、状态、回收站标记）",
   "columns": [
    {
     "name": "post_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "content",
     "type": "TEXT",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "image_path",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(16)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "published"
    },
    {
     "name": "reject_reason",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "deleted_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "deleted_by",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "appeal_status",
     "type": "VARCHAR(16)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "appeal_reason",
     "type": "VARCHAR(500)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "appeal_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "comment_count",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_post_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "relic_variant",
   "domain": "改表新增",
   "desc": "藏品的稀有度变体（效果数值不同）",
   "columns": [
    {
     "name": "variant_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "relic_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "relic.relic_id",
     "default": null
    },
    {
     "name": "rarity",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "effect_text",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": "uq_relic_variant",
     "cols": [
      "relic_id",
      "rarity"
     ]
    }
   ],
   "checks": [
    {
     "name": "ck_variant_rarity",
     "sql": "rarity >= 1 AND rarity <= 6"
    }
   ],
   "indexes": [
    {
     "name": "ix_relic_variant_relic_id",
     "cols": [
      "relic_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "run",
   "domain": "对局",
   "desc": "一局探索：状态机与结算结果",
   "columns": [
    {
     "name": "run_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(9)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "RunStatus.ACTIVE"
    },
    {
     "name": "outcome_layer",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "outcome_score",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "outcome_ending",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "update_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_run_status",
     "cols": [
      "status"
     ],
     "unique": false
    },
    {
     "name": "ix_run_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "snapshot",
   "domain": "对局",
   "desc": "一局在某个决策时点的全量状态（中心表）",
   "columns": [
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(11)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "SnapshotStatus.PENDING"
    },
    {
     "name": "theme_version",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "difficulty",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "squad",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "region_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "region.region_id",
     "default": null
    },
    {
     "name": "target_hp",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "hope",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "originium",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "action_point",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "ending_progress_json",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "global_conf",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "current_node_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "deleted_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "content_hash",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "is_sandbox",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": "uq_snapshot_content",
     "cols": [
      "user_id",
      "content_hash"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_snapshot_content_hash",
     "cols": [
      "content_hash"
     ],
     "unique": false
    },
    {
     "name": "ix_snapshot_status",
     "cols": [
      "status"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "sponsorship",
   "domain": "改表新增",
   "desc": "一次性赞助记录（赞助即获 pro 能力，不续费）",
   "columns": [
    {
     "name": "vip_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "level",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "1"
    },
    {
     "name": "points",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "source",
     "type": "VARCHAR(16)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "sponsorship"
    },
    {
     "name": "revoked_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "expire_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": null,
     "cols": [
      "user_id"
     ]
    }
   ],
   "checks": [
    {
     "name": "ck_vip_level",
     "sql": "level >= 1"
    },
    {
     "name": "ck_vip_points",
     "sql": "points >= 0"
    }
   ],
   "indexes": []
  },
  {
   "name": "comment",
   "domain": "社区",
   "desc": "帖子评论（软删除可恢复）",
   "columns": [
    {
     "name": "comment_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "post_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "post.post_id",
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "content",
     "type": "TEXT",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(16)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "published"
    },
    {
     "name": "deleted_at",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "deleted_by",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_comment_post_id",
     "cols": [
      "post_id"
     ],
     "unique": false
    },
    {
     "name": "ix_comment_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "correction",
   "domain": "识别",
   "desc": "人工纠错样本：字段、原值/新值、审核状态",
   "columns": [
    {
     "name": "correction_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "field_path",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "old_value",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "new_value",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(8)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "CorrectionStatus.PENDING"
    },
    {
     "name": "review_note",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "reviewer_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    },
    {
     "name": "review_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_correction_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    },
    {
     "name": "ix_correction_status",
     "cols": [
      "status"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "field_confidence",
   "domain": "识别",
   "desc": "字段级置信度，可定位到具体对象与字段",
   "columns": [
    {
     "name": "field_conf_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "subject_type",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "subject_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "field_path",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "value_json",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "conf",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    }
   ],
   "unique": [
    {
     "name": "uq_field_conf",
     "cols": [
      "snapshot_id",
      "subject_type",
      "subject_id",
      "field_path"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_field_confidence_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "loadout_item",
   "domain": "改表新增",
   "desc": "预设成员（多态引用干员或藏品变体）",
   "columns": [
    {
     "name": "item_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "preset_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "loadout_preset.preset_id",
     "default": null
    },
    {
     "name": "entity_type",
     "type": "VARCHAR(13)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "entity_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "quantity",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "1"
    }
   ],
   "unique": [
    {
     "name": "uq_loadout_member",
     "cols": [
      "preset_id",
      "entity_type",
      "entity_id"
     ]
    }
   ],
   "checks": [
    {
     "name": "ck_loadout_qty",
     "sql": "quantity >= 1"
    }
   ],
   "indexes": [
    {
     "name": "ix_loadout_item_preset_id",
     "cols": [
      "preset_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "node",
   "domain": "对局",
   "desc": "地图节点：类型、状态、坐标、置信度",
   "columns": [
    {
     "name": "node_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "node_type",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "state",
     "type": "VARCHAR(16)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "unexplored"
    },
    {
     "name": "marker_type",
     "type": "VARCHAR(32)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "pos_x",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "pos_y",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "conf",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_node_node_type",
     "cols": [
      "node_type"
     ],
     "unique": false
    },
    {
     "name": "ix_node_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "post_report",
   "domain": "社区",
   "desc": "帖子举报记录（new / handled）",
   "columns": [
    {
     "name": "report_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "post_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "post.post_id",
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "reason",
     "type": "VARCHAR(300)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(16)",
     "nullable": false,
     "pk": false,
     "fk": null,
     "default": "new"
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_post_report_post_id",
     "cols": [
      "post_id"
     ],
     "unique": false
    },
    {
     "name": "ix_post_report_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "recognition_job",
   "domain": "识别",
   "desc": "识别任务：状态与幂等键",
   "columns": [
    {
     "name": "job_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "idempotency_key",
     "type": "VARCHAR(128)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(10)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "RecognitionStatus.PENDING"
    },
    {
     "name": "image_asset_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "image_asset.image_asset_id",
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "error_code",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_recognition_job_idempotency_key",
     "cols": [
      "idempotency_key"
     ],
     "unique": true
    },
    {
     "name": "ix_recognition_job_status",
     "cols": [
      "status"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "recruitment_ticket",
   "domain": "改表新增",
   "desc": "招募券（凭证模型，含活动限领）",
   "columns": [
    {
     "name": "ticket_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "campaign_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(7)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "TicketStatus.UNUSED"
    },
    {
     "name": "used_snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "expire_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [
    {
     "name": "ck_ticket_status_snapshot",
     "sql": "(status = 'used' AND used_snapshot_id IS NOT NULL) OR (status <> 'used' AND used_snapshot_id IS NULL)"
    }
   ],
   "indexes": [
    {
     "name": "ix_recruitment_ticket_status",
     "cols": [
      "status"
     ],
     "unique": false
    },
    {
     "name": "ix_recruitment_ticket_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    },
    {
     "name": "uq_ticket_campaign",
     "cols": [
      "user_id",
      "campaign_id"
     ],
     "unique": true
    }
   ]
  },
  {
   "name": "route",
   "domain": "对局",
   "desc": "推荐路线（Top-3，含评分与理由）",
   "columns": [
    {
     "name": "route_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "user_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "mode",
     "type": "VARCHAR(15)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "rank",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "score",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "explanation",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "risk_note",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "weight_json",
     "type": "TEXT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "weight_hash",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(9)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "RouteStatus.GENERATED"
    },
    {
     "name": "is_edited",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "is_favorited",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "0"
    },
    {
     "name": "parent_route_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "route.route_id",
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_route_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    },
    {
     "name": "ix_route_user_id",
     "cols": [
      "user_id"
     ],
     "unique": false
    },
    {
     "name": "ix_route_weight_hash",
     "cols": [
      "weight_hash"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "run_snapshot",
   "domain": "对局",
   "desc": "对局内多帧快照的顺序关联",
   "columns": [
    {
     "name": "run_snapshot_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "run_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "run.run_id",
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "order_seq",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    }
   ],
   "unique": [
    {
     "name": "uq_run_order",
     "cols": [
      "run_id",
      "order_seq"
     ]
    },
    {
     "name": "uq_run_snapshot",
     "cols": [
      "run_id",
      "snapshot_id"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_run_snapshot_run_id",
     "cols": [
      "run_id"
     ],
     "unique": false
    },
    {
     "name": "ix_run_snapshot_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "snapshot_relic_holding",
   "domain": "改表新增",
   "desc": "某局面持有哪个变体、几个",
   "columns": [
    {
     "name": "holding_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "variant_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "relic_variant.variant_id",
     "default": null
    },
    {
     "name": "quantity",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "1"
    }
   ],
   "unique": [
    {
     "name": "uq_holding",
     "cols": [
      "snapshot_id",
      "variant_id"
     ]
    }
   ],
   "checks": [
    {
     "name": "ck_holding_qty",
     "sql": "quantity >= 1"
    }
   ],
   "indexes": [
    {
     "name": "ix_snapshot_relic_holding_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "snapshot_share",
   "domain": "改表新增",
   "desc": "局面分享（多对多，含 view/edit 权限）",
   "columns": [
    {
     "name": "share_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "from_user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "to_user_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "user.user_id",
     "default": null
    },
    {
     "name": "permission",
     "type": "VARCHAR(4)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "SharePermission.VIEW"
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": "uq_share",
     "cols": [
      "snapshot_id",
      "to_user_id"
     ]
    }
   ],
   "checks": [
    {
     "name": "ck_share_not_self",
     "sql": "from_user_id <> to_user_id"
    }
   ],
   "indexes": [
    {
     "name": "ix_snapshot_share_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "node_edge",
   "domain": "对局",
   "desc": "节点之间的连接边（有向）",
   "columns": [
    {
     "name": "edge_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "snapshot_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "snapshot.snapshot_id",
     "default": null
    },
    {
     "name": "from_node_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "node.node_id",
     "default": null
    },
    {
     "name": "to_node_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "node.node_id",
     "default": null
    }
   ],
   "unique": [
    {
     "name": "uq_edge",
     "cols": [
      "snapshot_id",
      "from_node_id",
      "to_node_id"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_node_edge_snapshot_id",
     "cols": [
      "snapshot_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "recognition_attempt",
   "domain": "改表新增",
   "desc": "识别任务的每次重试记录",
   "columns": [
    {
     "name": "attempt_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "job_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "recognition_job.job_id",
     "default": null
    },
    {
     "name": "attempt_no",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "status",
     "type": "VARCHAR(10)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "RecognitionStatus.PENDING"
    },
    {
     "name": "error_code",
     "type": "VARCHAR(64)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "cost_ms",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "create_time",
     "type": "DATETIME",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": "utcnow"
    }
   ],
   "unique": [
    {
     "name": "uq_attempt_no",
     "cols": [
      "job_id",
      "attempt_no"
     ]
    }
   ],
   "checks": [],
   "indexes": [
    {
     "name": "ix_recognition_attempt_job_id",
     "cols": [
      "job_id"
     ],
     "unique": false
    }
   ]
  },
  {
   "name": "route_step",
   "domain": "对局",
   "desc": "路线中的每一步：顺序、消耗、收益区间、失败率",
   "columns": [
    {
     "name": "route_step_id",
     "type": "INTEGER",
     "nullable": false,
     "pk": true,
     "fk": null,
     "default": null
    },
    {
     "name": "route_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "route.route_id",
     "default": null
    },
    {
     "name": "node_id",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": "node.node_id",
     "default": null
    },
    {
     "name": "step_index",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "action_point_cost",
     "type": "INTEGER",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "expected_gain_low",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "expected_gain_high",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "fail_probability",
     "type": "FLOAT",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    },
    {
     "name": "gain_note",
     "type": "VARCHAR(255)",
     "nullable": true,
     "pk": false,
     "fk": null,
     "default": null
    }
   ],
   "unique": [],
   "checks": [],
   "indexes": [
    {
     "name": "ix_route_step_route_id",
     "cols": [
      "route_id"
     ],
     "unique": false
    }
   ]
  }
 ]
};
