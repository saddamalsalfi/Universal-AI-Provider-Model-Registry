-- Install in a dedicated APEX-enabled schema. Replace host at deployment.
-- Web credential UAIREG_RUNTIME: HTTP Header / Authorization, valid only for this HTTPS prefix.
create or replace package uaireg_client authid definer as
  function chat_models return clob;
end;
/
create or replace package body uaireg_client as
  function chat_models return clob is
    l_body clob;
  begin
    l_body := apex_web_service.make_rest_request(
      p_url => 'https://registry.example/v1/runtime/models?app=portal' || chr(38) || 'channel=chat',
      p_http_method => 'GET', p_transfer_timeout => 15,
      p_credential_static_id => 'UAIREG_RUNTIME');
    if apex_web_service.g_status_code <> 200 then
      raise_application_error(-20001,'Registry request failed');
    end if;
    return l_body;
  end;
end;
/
-- In an authorized APEX session:
select model, target_id from json_table(uaireg_client.chat_models(), '$[*]'
  columns(model varchar2(240) path '$.model', target_id varchar2(80) path '$.target_id'));
