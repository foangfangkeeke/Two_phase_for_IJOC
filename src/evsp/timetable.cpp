#include "day.hpp"

// The first plug window is independent of the turnaround time in Trip::ready().
constexpr int firstWindowMin=5;

// EC.6 uses the timetable alone. This is separate from presolve on fixed roads.
double dailyBound(const Day& d,const set<Edge>& candidates,const string& name,ostream& detail){
    double H=0,p=d.rate*d.eta;
    for(auto& line:d.lines){
        map<int,IV> departures,available;
        IV times;
        double E=0,W=0,P=0,minBack=1e20,minEnergy=1e20;
        int delta=100000;
        for(int i:line.trips){
            auto& t=d.t.at(i);
            departures[t.start()].push_back(t.dep());
            available[t.end()].push_back(t.ready());
            times.push_back(t.dep());
            delta=min(delta,t.ready()-t.dep());
            double energy=0,charge=0;
            for(int k=0;k<countOf(t.s)-1;k++){
                energy+=d.perkm*d.km.at(t.edge(k));
                if(candidates.count(t.edge(k)))charge+=d.wrate*d.eff*t.minutes(k);
            }
            E+=energy;W+=charge;minEnergy=min(minEnergy,energy-charge);
        }
        int buses=0;
        auto by=[](const IV& v,int t){return int(upper_bound(v.begin(),v.end(),t)-v.begin());};
        for(auto& [s,v]:departures){
            auto& a=available.at(s);sort(a.begin(),a.end());sort(v.begin(),v.end());
            int m=0;
            for(int t:v)m=max(m,by(v,t)-by(a,t));
            int h=m+countOf(a)-countOf(v);
            buses+=m;
            if(m)E+=m*d.out.at(s);
            if(h){E+=h*d.back.at(s);minBack=min(minBack,d.back.at(s));}
            if(d.stations.count(s)){
                // A duty start and a connection have different maximum plug times.
                P+=p*(m*firstWindowMin+(countOf(v)-m)*windowMin);
            }
        }
        require(buses==line.fleet,"terminal fleet count");
        sort(times.begin(),times.end());
        double day=max(0.,E-P-W)/(buses*d.band),win=0;
        for(int j=0;j*buses<countOf(times);j++){
            int span=100000,tail=0;
            for(int k=j*buses;k<countOf(times);k++){
                tail=times[k]-times[k-j*buses];span=min(span,tail);
            }
            auto need=[&](int x,double last){
                return ((j+1)*minEnergy+last-p*min(j*windowMin,max(0,x-j*delta)))/d.band;
            };
            win=max({win,need(span,0),need(tail,minBack)});
        }
        double best=1e30;int capacity=0;
        for(int k=d.minB;k<=d.maxB;k+=step)if(k+1e-8>=max(day,win)){
            double start=min(E,buses*k*d.band),mid=E-start,dwc=max(0.,mid-P);
            double cost=k*d.bat*buses+start*d.night/d.eta+(mid-dwc)*d.day/d.eta+dwc*d.day/d.eff;
            if(cost<best){best=cost;capacity=k;}
        }
        require(capacity>0,"empty set of batteries");H+=best;
        detail<<name<<','<<line.name<<','<<buses<<','<<E<<','<<W<<','<<P<<','<<day<<','<<win<<','<<capacity<<','<<best<<'\n';
    }
    return H;
}

// Select one candidate set for all five timetables. Probabilities enter H only.
void fiveScenarios(int n,ostream& detail,ostream& summary){
    auto cfg=readRows("data/R"+to_string(n)+"_N5_data/scenarioCfg.txt");
    require(stoi(cfg.at(0).at(0))==5 && cfg.size()==6,"expected five scenarios");
    vector<Day> days;
    DV weights;
    map<Edge,long long> score;
    for(int i=1;i<countOf(cfg);i++){
        weights.push_back(stod(cfg[i].at(1)));
        require(weights.back()>=0,"negative scenario probability");
        // F=0 skips individual candidate sets.
        days.emplace_back(n,0,false,cfg[i].at(0));
        for(const auto& t:days.back().t)
            for(int k=0;k<countOf(t.s)-1;k++)score[t.edge(k)]+=t.minutes(k);
    }
    require(abs(accumulate(weights.begin(),weights.end(),0.)-1)<1e-10,"scenario probabilities");
    vector<Edge> links;
    for(const auto& entry:score)links.push_back(entry.first);
    // The stable sort preserves the map's ascending station-pair order on ties.
    stable_sort(links.begin(),links.end(),[&](Edge u,Edge v){return score.at(u)>score.at(v);});
    for(int f:{10,20,50}){
        require(countOf(links)>=f,"not enough roads");
        set<Edge> candidates(links.begin(),links.begin()+f);
        string name="R"+to_string(n)+"-S5-F"+to_string(f)+"-C4";
        double H=0;
        for(int i=0;i<countOf(days);i++){
            H+=weights[i]*dailyBound(days[i],candidates,name+","+cfg[i+1][0],detail);
        }
        summary<<name<<','<<H<<'\n';
    }
}

int main(int argc,char** argv)try{
    bool s5=argc==2 && string(argv[1])=="--s5";
    require(argc==1 || s5,"usage: timetable [--s5]");
    ofstream detail(s5?"H_S5_by_route.csv":"H_by_route.csv"),summary(s5?"H_S5.csv":"H.csv");
    detail<<setprecision(17)<<"case,"<<(s5?"scenario,":"")<<"route,buses,E,W,P,day,window,capacity,H_r\n";
    summary<<setprecision(17)<<"case,H\n";
    for(int n:{3,12,28}){
        if(s5){
            fiveScenarios(n,detail,summary);
            continue;
        }
        for(int f:{10,20,50}){
            string name="R"+to_string(n)+"-F"+to_string(f);
            Day d(n,f,false);
            set<Edge> candidates(d.links.begin(),d.links.end());
            summary<<name<<','<<dailyBound(d,candidates,name,detail)<<'\n';
        }
    }
    require(detail.good()&&summary.good(),"cannot write H");
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
