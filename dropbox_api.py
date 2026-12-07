<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>MuleSoft {env_name} Health Report</title>
</head>
<body style="margin:0;padding:0;background:#f3f4f6;font-family:Segoe UI,Arial,sans-serif;color:#1f2937;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#f3f4f6" style="background:#f3f4f6;padding:24px 0;">
<tr><td align="center">
<table role="presentation" width="760" cellpadding="0" cellspacing="0" bgcolor="#ffffff" style="background:#ffffff;border:1px solid #e5e7eb;">

  <tr><td bgcolor="#0b3d5c" style="background:#0b3d5c;padding:20px 24px;">
    <div style="font-size:12px;color:#9cc3dc;letter-spacing:1px;">CDI ENGINEERING · CLOUDHUB 2.0</div>
    <div style="font-size:22px;color:#ffffff;font-weight:600;margin-top:4px;">{env_name} Daily Health Report</div>
    <div style="font-size:13px;color:#cfe3f0;margin-top:6px;">{report_date} · 00:00&ndash;23:59 {tz_name} · Environment: <b>{env_name}</b> · {app_count} apps</div>
  </td></tr>

  <tr><td style="padding:16px 24px 0 24px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="{banner_bg}" style="background:{banner_bg};border:1px solid {banner_border};">
      <tr><td style="padding:10px 14px;font-size:14px;">
        <b style="color:{banner_fg};">&#9679; {banner_label}</b> &nbsp;{healthy} healthy · <b>{warning} warning</b> · <b>{critical} critical</b>
      </td></tr>
    </table>
  </td></tr>

  <tr><td style="padding:16px 24px 0 24px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      <tr>
        <td width="25%" style="padding:4px;"><table role="presentation" width="100%" style="border:1px solid #e5e7eb;"><tr><td style="padding:10px;">
          <div style="font-size:11px;color:#6b7280;">REQUESTS</div>
          <div style="font-size:22px;font-weight:600;">{total_requests}</div></td></tr></table></td>
        <td width="25%" style="padding:4px;"><table role="presentation" width="100%" style="border:1px solid #e5e7eb;"><tr><td style="padding:10px;">
          <div style="font-size:11px;color:#6b7280;">5XX ERROR RATE</div>
          <div style="font-size:22px;font-weight:600;">{error_rate}</div>
          <div style="font-size:11px;color:#6b7280;">{errors_5xx} errors</div></td></tr></table></td>
        <td width="25%" style="padding:4px;"><table role="presentation" width="100%" style="border:1px solid #e5e7eb;"><tr><td style="padding:10px;">
          <div style="font-size:11px;color:#6b7280;">AVG / P95 RESPONSE</div>
          <div style="font-size:22px;font-weight:600;">{avg_ms} / {p95_ms} ms</div></td></tr></table></td>
        <td width="25%" style="padding:4px;"><table role="presentation" width="100%" style="border:1px solid #e5e7eb;"><tr><td style="padding:10px;">
          <div style="font-size:11px;color:#6b7280;">PEAK HOUR</div>
          <div style="font-size:22px;font-weight:600;">{peak_hour}</div>
          <div style="font-size:11px;color:#6b7280;">{peak_requests} req · {peak_rps} rps</div></td></tr></table></td>
      </tr>
    </table>
  </td></tr>

  <tr><td style="padding:20px 24px 0 24px;">
    <div style="font-size:15px;font-weight:600;margin-bottom:8px;">Hourly requests &amp; 5xx spikes</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-bottom:1px solid #d1d5db;">
      <tr valign="bottom" style="height:90px;">{hourly_bars}</tr>
    </table>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:10px;color:#6b7280;">
      <tr><td>00</td><td align="center">06</td><td align="center">12</td><td align="center">18</td><td align="right">23</td></tr>
    </table>
    <div style="font-size:11px;color:#6b7280;margin-top:4px;"><span style="color:#3b82f6;">&#9632;</span> requests &nbsp; <span style="color:#dc2626;">&#9632;</span> 5xx rate over critical threshold: {error_spikes}</div>
  </td></tr>

  <tr><td style="padding:20px 24px 0 24px;">
    <div style="font-size:15px;font-weight:600;margin-bottom:8px;">Needs attention</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:13px;">{attention_rows}</table>
  </td></tr>

  <tr><td style="padding:20px 24px 0 24px;">
    <div style="font-size:15px;font-weight:600;margin-bottom:8px;">Per-app usage &amp; runtime (24h)</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:12px;border-collapse:collapse;">
      <tr bgcolor="#f9fafb" style="background:#f9fafb;color:#6b7280;font-size:11px;">
        <td style="padding:6px;border-bottom:1px solid #e5e7eb;">App</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">Requests</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">5xx %</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">Avg / p95 ms</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">CPU avg / max</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">Heap avg / max</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">Threads max</td>
        <td align="right" style="padding:6px;border-bottom:1px solid #e5e7eb;">GC time</td>
        <td align="center" style="padding:6px;border-bottom:1px solid #e5e7eb;">Status</td>
      </tr>
      {app_rows}
    </table>
  </td></tr>

  <tr><td style="padding:20px 24px 0 24px;">
    <div style="font-size:15px;font-weight:600;margin-bottom:8px;">HTTP status mix</div>
    <table role="presentation" width="50%" cellpadding="0" cellspacing="0" style="font-size:12px;">{status_mix_rows}</table>
  </td></tr>

  <tr><td style="padding:24px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid #e5e7eb;">
      <tr><td style="padding-top:12px;font-size:11px;color:#6b7280;line-height:1.6;">
        Thresholds: {thresholds}<br>
        Source: Anypoint Monitoring Metrics API · Generated {generated_at} · Full per-app data in the attached CSV
      </td></tr>
    </table>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>
