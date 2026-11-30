# Class Diagrams

Hussein, Mohammad Hider Ahmad, Mohamed Alhmood

## Singleton

```mermaid
classDiagram
    class SessionManager {
        <<Singleton>>
        -_instance : SessionManager$
        -_instance_lock : Lock$
        -_construction_key : object$
        -_sessions : dict~str, UserSession~
        -_lock : Lock
        +idle_timeout : timedelta
        -SessionManager(key)
        +get_instance() SessionManager$
        +create_session(user_id) UserSession
        +get_session(token) UserSession
        +end_session(token) void
        +end_all_sessions_for(user_id) void
        +active_count() int
        +clear() void
        -_purge_expired(now) void
    }
    class UserSession {
        +token : str
        +user_id : int
        +created_at : datetime
        +last_seen : datetime
        +csrf_token : str
    }
    class auth_session {
        <<client>>
        +load_logged_in_user() void
        +log_in(user_id) void
        +log_out() void
    }
    SessionManager --> SessionManager : _instance
    SessionManager "1" o-- "*" UserSession : _sessions
    auth_session ..> SessionManager : get_instance()
```

`SessionManager` keeps every logged-in session on the server, and `get_instance()` is the only way to get it: the constructor is private and the instance is created lazily under a lock. There can only be one, because it *is* the list of who's logged in.

## Chain of Responsibility

```mermaid
classDiagram
    class RecoveryHandler {
        <<abstract>>
        #_successor : RecoveryHandler
        +set_successor(successor) void
        +handle_request(request) RecoveryRequest*
        #_pass_to_successor(request) RecoveryRequest
        #_fail(request, reason) RecoveryRequest
        #_answer_matches(request, position) bool
    }
    class FirstQuestionHandler {
        +QUESTION_POSITION : int$
        +handle_request(request) RecoveryRequest
    }
    class SecondQuestionHandler {
        +QUESTION_POSITION : int$
        +handle_request(request) RecoveryRequest
    }
    class ThirdQuestionHandler {
        +QUESTION_POSITION : int$
        +handle_request(request) RecoveryRequest
    }
    class RecoveryRequest {
        +email : str
        +answers : dict
        +user : User
        +approved : bool
        +reset_token : str
        +failure : str
        +failed_at : str
        +locked_until : datetime
        +passed : list
    }
    class password_recovery {
        <<client>>
        +build_chain() RecoveryHandler
        +attempt_recovery(email, answers) RecoveryRequest
    }
    RecoveryHandler <|-- FirstQuestionHandler
    RecoveryHandler <|-- SecondQuestionHandler
    RecoveryHandler <|-- ThirdQuestionHandler
    RecoveryHandler --> RecoveryHandler : _successor
    RecoveryHandler ..> RecoveryRequest : handles
    password_recovery ..> FirstQuestionHandler : builds chain 1 → 2 → 3
```

Password recovery passes a `RecoveryRequest` down three separate handlers, one per security question, and any wrong answer stops it. Handler 1 also checks that the account exists and isn't locked, and handler 3 approves the request and issues the single-use reset token.
