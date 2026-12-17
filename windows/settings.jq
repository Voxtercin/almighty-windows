# The jq filter that merges almighty's settings into the user's: a copy of the
# one in install, kept identical by windows/tests/test-manifests.ps1.
.[0] as $u | .[1] as $a
  | def union($mine; $ours): reduce (($mine // []) + $ours)[] as $r
      ([]; if index([$r]) then . else . + [$r] end);
  ($u * $a)
  | reduce ("allow", "ask", "deny") as $k (.;
      if ($a.permissions[$k] | type) != "array" or ($u.permissions | type) != "object"
        or (($u.permissions[$k] | type) | IN("array", "null") | not) then .
      else .permissions[$k] = union($u.permissions[$k]; $a.permissions[$k])
      end)
  | if ($a.deniedMcpServers | type) == "array" and (($u.deniedMcpServers | type) | IN("array", "null"))
    then .deniedMcpServers = union($u.deniedMcpServers; $a.deniedMcpServers) else . end
