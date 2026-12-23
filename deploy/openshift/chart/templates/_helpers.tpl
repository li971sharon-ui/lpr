{{- define "pw.name" -}}
{{- if gt (len .Release.Name) 44 }}{{ fail "Keep release name at 44 characters or less" }}{{ end -}}
{{ .Release.Name }}
{{- end }}
{{- define "pw.labels" -}}
app.kubernetes.io/name: platewise
app.kubernetes.io/instance: {{ .Release.Name | quote }}
{{- end }}
{{- define "pw.sec" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
runAsNonRoot: true
capabilities:
  drop: ["ALL"]
{{- end }}
{{- define "pw.app" -}}{{ .Values.registry }}/app@{{ .Values.imageDigests.app }}{{- end }}
{{- define "pw.gateway" -}}{{ .Values.registry }}/gateway@{{ .Values.imageDigests.gateway }}{{- end }}
{{- define "pw.identity" -}}{{ .Values.registry }}/identity@{{ .Values.imageDigests.identity }}{{- end }}
