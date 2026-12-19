# Checks never run the generated program or link a user-supplied library.
# All well-typed templates that take the first sample share one probe process.
# A type mismatch starts a fresh compiler on the same declaration, so no
# partially constructed syntax tree or diagnostics escape a failed attempt.
fpp_check_inline() {
  local id next=1 previous=0 sample trials line name result label default_error
  local progress="$tmp/audit" log="$tmp/inline-log"
  default_error="$tmp/first-error"
  [[ -s "$device.unchecked" ]] || return 0
  read -r id < "$device.unchecked"
  [[ $id == <-> ]] || return 2
  while true; do
    : > "$progress"
    result=0
    FPLUS_CHECK_WITNESS="$id $next" "$exe" "$src" audit "$tmp/probe" "$progress" 2>"$log" || result=$?
    if ((result==0));then
      if ((stats)) && [[ -s "$progress" ]];then
        print -u2 -- 'fpp: inline templates validated with representative inputs'
      fi
      return 0
    fi
    if ((result!=1)) || [[ ! -s "$progress" ]];then cat "$log" >&2;return "$result";fi
    read -r id sample trials line name < <(tail -n 1 "$progress")
    [[ $id == <-> && $sample == <-> && $trials == <-> ]] || { cat "$log" >&2;return 1; }
    if grep -Eq '\[FPP110[12]\]|"code":"FPP110[12]"' "$log";then
      cat "$log" >&2
      return 1
    fi
    if ((id!=previous));then
      cp "$log" "$default_error"
      previous=$id
    fi
    if ((sample>=trials));then
      cat "$default_error" >&2
      if ((!json_diags));then
        print -u2 -- "fpp: no representative input type checked '$name' at line $line. Add a typed signature or an example call in a typed function."
      fi
      return 1
    fi
    next=$((sample+1))
  done
}
