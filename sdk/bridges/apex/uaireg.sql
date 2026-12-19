-- Configure a Web Credential UAIREG_RUNTIME: HTTP Header Authorization (Bearer application key).
-- Restrict it to the gateway origin. Adjust both constants for the site.
create or replace package uaireg_client authid definer as
  function models return clob;
  function chat(p_text in varchar2) return clob;
end;
/
create or replace package body uaireg_client as
  c_base constant varchar2(512) := 'https://registry.example/v1/runtime/';
  c_app constant varchar2(80) := 'portal';
  function call_api(p_path varchar2, p_method varchar2, p_body clob default null) return clob is
    v_response clob;
  begin
    apex_web_service.set_request_headers(p_name_01=>'Content-Type', p_value_01=>'application/json');
    v_response := apex_web_service.make_rest_request(
      p_url=>c_base || p_path, p_http_method=>p_method, p_body=>p_body,
      p_transfer_timeout=>65, p_credential_static_id=>'UAIREG_RUNTIME');
    if apex_web_service.g_status_code <> 200 then raise_application_error(-20001,'Gateway error'); end if;
    return v_response;
  end;
  function models return clob is
  begin
    return call_api('models?app='||c_app||chr(38)||'channel=chat','GET');
  end;
  function chat(p_text in varchar2) return clob is
    v_body clob;
  begin
    select json_object('app' value c_app, 'channel' value 'chat','text' value p_text returning clob) into v_body from dual;
    return call_api('chat','POST',v_body);
  end;
end;
/
