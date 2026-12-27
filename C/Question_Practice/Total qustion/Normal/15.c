#include <stdio.h>

int main()
{
    int n;
    printf("enter your numert = ");
    scanf("%d", &n);
    if (n >= 100 && n <= 999)
    {
        printf("this is a 3 digit number \n");
    }
    else
        printf("this is not  a 3 digit number \n");

    return 0;
}