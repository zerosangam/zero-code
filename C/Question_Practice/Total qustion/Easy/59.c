#include <stdio.h>
float average(int a, int b,int c)
{
    return (a+b+c)/3.0;
}

int main()
{
    int a, b,c;
    printf("Enter i number : \n");
    scanf("%d", &a);
    printf("Enter ii number : \n");
    scanf("%d", &b);
    printf("Enter iii number : \n");
    scanf("%d", &c);
    printf("he total average : %.3f \n", average(a, b,c));

    return 0;
}