"""Use PyYAML and jsonschema with OpenShift and Kubernetes Swagger 2 definitions."""
import sys,json,yaml
from jsonschema import Draft4Validator
kube,ocp,*paths=sys.argv[1:]
defs={**json.load(open(ocp))['definitions'],**json.load(open(kube))['definitions']}
for k,schema in defs.items():
    if k.endswith('.IntOrString'):
        schema['type']=['integer','string']
    if k.endswith('.Quantity'):
        schema['type']=['integer','number','string']
    if 'properties' in schema and 'additionalProperties' not in schema:
        schema['additionalProperties']=False
for path in paths:
    docs=list(yaml.safe_load_all(open(path)))
    for doc in docs:
        k=doc['kind']
        group={'PodDisruptionBudget':'io.k8s.api.policy.v1','HorizontalPodAutoscaler':'io.k8s.api.autoscaling.v2','Role':'io.k8s.api.rbac.v1','Route':'com.github.openshift.api.route.v1','NetworkPolicy':'io.k8s.api.networking.v1','Deployment':'io.k8s.api.apps.v1'}.get(k,'io.k8s.api.core.v1')
        validator=Draft4Validator({'definitions':defs,'$ref':'#/definitions/'+group+'.'+k})
        errors=list(validator.iter_errors(doc))
        if errors:raise ValueError([(e.json_path,e.message[:180]) for e in errors][:5])
    bykind={d['kind']:d for d in docs}
    if 'Deployment' in bykind:
        deployments={d['metadata']['labels']['app.kubernetes.io/component']:d['spec'] for d in docs if d['kind']=='Deployment'}
        assert set(deployments)=={'web','worker'}
        hpa={d['spec']['scaleTargetRef']['name']:d['spec'] for d in docs if d['kind']=='HorizontalPodAutoscaler'}
        assert sum(d['kind']=='PodDisruptionBudget' for d in docs)==2
        for role,dep in deployments.items():
            assert dep['strategy']['rollingUpdate']=={'maxSurge':1,'maxUnavailable':0}
            name=dep['selector']['matchLabels']['app.kubernetes.io/instance']+'-'+role
            assert dep.get('replicas',0)>=2 or hpa[name]['minReplicas']>=2
            pod=dep['template']['spec']
            assert not pod['automountServiceAccountToken']
            assert len(pod['topologySpreadConstraints'])==2
            for c in pod['containers']+pod['initContainers']:
                assert '@sha256:' in c['image'] and c['securityContext']['readOnlyRootFilesystem']
            if role=='worker':
                assert not any('secret' in v for v in pod['volumes'])
                assert len(pod['containers'])==1
        if 'PersistentVolumeClaim' in bykind:
            assert bykind['PersistentVolumeClaim']['spec']['accessModes']==['ReadWriteMany']
        assert bykind['Route']['spec']['tls']['termination']=='reencrypt'
        assert bykind['Service']['spec']['selector']==deployments['web']['selector']['matchLabels']
    print(path,len(docs),'objects passed schema and topology checks')
