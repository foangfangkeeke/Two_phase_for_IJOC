#include "model.hpp"
#include <filesystem>
#include <chrono>
#include <mutex>
namespace fs=std::filesystem;
using Clock=chrono::steady_clock;
struct Optimizer{
    copt_env* env=nullptr;
    copt_prob* prob=nullptr;
    Optimizer(){check(COPT_CreateEnv(&env));check(COPT_CreateProb(env,&prob));}
    ~Optimizer(){COPT_DeleteProb(&prob);COPT_DeleteEnv(&env);}
    int integer(const char* k){int n=0;check(COPT_GetIntAttr(prob,k,&n));return n;}
    double real(const char* k){double n=0;check(COPT_GetDblAttr(prob,k,&n));return n;}
};
struct Trace{
    mutex lock;
    Clock::time_point start;
    ofstream log;
    double cap=0, first=-1, better=-1, one=-1, oneLB=0, oneUB=0;
    void observe(double t,double obj,double lb){
        if(!(obj>0 && obj<1e25))return;
        if(first<0)first=t;
        if(better<0 && cap>0 && obj<cap-1e-4)better=t;
        if(one<0 && lb<=obj+1e-4 && (obj-lb)/obj<=0.01+1e-12){
            one=t;oneLB=lb;oneUB=obj;
        }
    }
    explicit Trace(const string& file):log(file){
        log<<"elapsed_s,incumbent,bound\n"<<setprecision(17);
    }
};
int COPT_CALL record(copt_prob*,void* cb,int context,void* data){
    auto& s=*static_cast<Trace*>(data);
    lock_guard<mutex> guard(s.lock);
    double obj=0,lb=0;
    int a=COPT_GetCallbackInfo(cb,COPT_CBINFO_BESTOBJ,&obj);
    int b=COPT_GetCallbackInfo(cb,COPT_CBINFO_BESTBND,&lb);
    if(a||b)return a?a:b;
    double elapsed=chrono::duration<double>(Clock::now()-s.start).count();
    if(context==COPT_CBCONTEXT_INCUMBENT)s.log<<elapsed<<','<<obj<<','<<lb<<endl;
    s.observe(elapsed,obj,lb);
    return 0;
}
int main(int argc,char** argv)try{
    require(argc==5,"evsp network F ea|fixed|full case-directory");
    int n=stoi(argv[1]),f=stoi(argv[2]);string mode=argv[3],folder=argv[4];
    require(mode=="ea"||mode=="fixed"||mode=="full","unknown mode");
    string out=folder+"/"+mode+"/";
    require(fs::create_directories(fs::path(folder)/mode),"output already present: "+out);
    Day day(n,f,mode=="ea");double cap=0;
    set<Edge> built;
    if(mode!="ea"){
        ifstream input(folder+"/ea/upper.txt");
        require(bool(input>>cap)&&cap>0,"missing EA UB");
        if(mode=="fixed"){
            ifstream layout(folder+"/ea/layout.txt");int count=0;
            require(bool(layout>>count),"EA layout not found");
            for(int i=0;i<count;i++){
                int a,b;require(bool(layout>>a>>b)&&day.price.count({a,b}),"invalid EA road");built.emplace(a,b);
            }
        }
    }
    ofstream bounds;
    if(mode=="fixed"){bounds.open(out+"bounds.csv");bounds<<setprecision(17);}
    Form model(day,mode,built,cap,bounds);
    if(mode=="fixed")bounds.close();
    {ofstream info(out+"inputs.json");info<<'{';model.metadata(info);info<<"}\n";}
    Trace trace(out+"incumbents.csv");
    Optimizer opt;
    auto prob=opt.prob;
    check(COPT_SetLogFile(prob,(out+"solver.log").c_str()));
    check(COPT_SetIntParam(prob,COPT_INTPARAM_LOGTOCONSOLE,0));
    check(COPT_SetIntParam(prob,COPT_INTPARAM_THREADS,threads));
    check(COPT_SetDblParam(prob,COPT_DBLPARAM_TIMELIMIT,limitSec));
    check(COPT_SetDblParam(prob,COPT_DBLPARAM_RELGAP,gap));
    if constexpr(gap==0){
        check(COPT_SetDblParam(prob,COPT_DBLPARAM_ABSGAP,0.0));
        for(const char* key:{COPT_DBLPARAM_RELGAP,COPT_DBLPARAM_ABSGAP}){
            double active=-1;check(COPT_GetDblParam(prob,key,&active));
            require(active==0,string("Nonzero COPT parameter ")+key);
        }
    }
    check(COPT_SetDblParam(prob,COPT_DBLPARAM_FEASTOL,1e-6));
    check(COPT_SetDblParam(prob,COPT_DBLPARAM_DUALTOL,1e-6));
    check(COPT_SetDblParam(prob,COPT_DBLPARAM_INTTOL,1e-5));
    model.m.load(prob);
    trace.cap=cap;
    int contexts=COPT_CBCONTEXT_INCUMBENT;
    if constexpr(gap==0)contexts|=COPT_CBCONTEXT_MIPNODE;
    check(COPT_SetCallback(prob,record,contexts,&trace));
    trace.start=Clock::now();
    check(COPT_Solve(prob));
    double wall=chrono::duration<double>(Clock::now()-trace.start).count();
    int status=opt.integer(COPT_INTATTR_STATUS),has=opt.integer(COPT_INTATTR_HASSOL);
    double lb=opt.real(COPT_DBLATTR_BESTBND),seconds=opt.real(COPT_DBLATTR_SOLVINGTIME);
    double obj=has?opt.real(COPT_DBLATTR_BESTOBJ):COPT_INFINITY;
    ostringstream result;
    result<<'{';model.metadata(result);
    result<<",\"status\":"<<status<<",\"nodes\":"<<opt.integer(COPT_INTATTR_NODECNT)
          <<",\"solver_seconds\":"<<seconds<<",\"wall_seconds\":"<<wall<<",\"lower\":"<<lb<<",\"objective\":";
    if(has)result<<obj<<",\"solver_gap\":"<<opt.real(COPT_DBLATTR_BESTGAP);
    else result<<"null,\"solver_gap\":null";
    if constexpr(gap==0){
        if(has)trace.observe(wall,obj,lb);
        auto metric=[&](const char* key,double value){
            result<<",\""<<key<<"\":";
            if(value>=0)result<<value;else result<<"null";
        };
        metric("first_solution_s",trace.first);
        metric("first_below_EA_s",trace.better);
        metric("observed_1pct_s",trace.one);
        metric("observed_1pct_lb",trace.one>=0?trace.oneLB:-1);
        metric("observed_1pct_ub",trace.one>=0?trace.oneUB:-1);
    }
    {ofstream raw(out+"result.json");raw<<result.str()<<"}\n";}
    cout<<out<<" status="<<status<<" seconds="<<seconds<<" lower="<<setprecision(14)<<lb<<" objective="<<obj<<endl;
    require(status==COPT_STATUS_OPTIMAL || status==COPT_STATUS_TIMEOUT,"unusable termination code "+to_string(status));
    require(isfinite(lb) && lb>-1e25 && lb<=min(obj,mode=="ea"?COPT_INFINITY:cap)+1e-4,"invalid dual bound");
    if(has){
        DV x(model.m.cost.size());check(COPT_GetSolution(prob,x.data()));
        model.m.verify(x,obj);
        ofstream sol(out+"solution.json");
        sol<<setprecision(17)<<result.str();model.exportPlan(sol,x);sol<<"}\n";
        if(mode=="ea"){
            ofstream ub(out+"upper.txt");ub<<setprecision(17)<<obj<<'\n';
            vector<Edge> selected;
            for(auto [e,v]:model.road)if(x[v]>.5)selected.push_back(e);
            ofstream layout(out+"layout.txt");layout<<selected.size()<<'\n';
            for(auto e:selected)layout<<e.first<<' '<<e.second<<'\n';
        }
    }else require(mode!="ea" && status==COPT_STATUS_TIMEOUT,"unexpected missing incumbent");
    return 0;
}catch(const exception& e){cerr<<"ERROR: "<<e.what()<<endl;return 1;}
